"""Athlete-initiated, explicitly scoped coach relationships.

A coach cannot self-join an athlete; an accepted request has zero diary access
until the athlete grants a specific scope. Permissions are checked on EVERY
read/write. Medical measurements and heart rate are never exposed here.
"""
from datetime import datetime, timezone
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from . import models as M
from .database import get_db
from .privacy import documents, has_consent
from .security import current_user
from .schemas import (CoachDiscoverabilityIn, CoachLinkRequestIn, CoachLinkResponseIn,
                      CoachLinkPermissionsIn, CoachRecommendationIn)
from .web_security import client_ip

router = APIRouter(tags=['Связь спортсмена с тренером'])


def require_role(role: str):
    def dep(user: M.User = Depends(current_user), db: Session = Depends(get_db)):
        if not has_consent(db, user.id, 'personal_data'):
            raise HTTPException(status_code=403, detail='Необходимо принять актуальное согласие на обработку персональных данных')
        if user.role != role:
            raise HTTPException(status_code=403, detail='Недостаточно прав для этой роли')
        return user
    return dep


athlete_only = require_role('athlete')
coach_only = require_role('coach')


def log_event(db: Session, actor: M.User, event: str, link: M.CoachLink, request: Request):
    db.add(M.AuditEvent(user_id=actor.id, event_type=event, resource_type='coach_link',
                        resource_id=str(link.id), ip_address=client_ip(request)[:45]))


def permission_event(db: Session, link: M.CoachLink, action: str, request: Request):
    db.add(M.CoachPermissionEvent(link_id=link.id, action=action,
                                   share_trainings=link.share_trainings,
                                   share_competitions=link.share_competitions,
                                   ip_address=client_ip(request)[:45]))


def as_link(link: M.CoachLink, viewer: str):
    peer = link.coach_user if viewer == 'athlete' else link.athlete_user
    return {'id':str(link.id), 'status':link.status,
            'share_trainings':link.share_trainings if link.status == 'accepted' else False,
            'share_competitions':link.share_competitions if link.status == 'accepted' else False,
            'peer_id':str(peer.id), 'peer_name':peer.display_name or 'Пользователь',
            'created_at':link.created_at.isoformat() if link.created_at else None,
            'responded_at':link.responded_at.isoformat() if link.responded_at else None}


def own_link(db: Session, link_id: UUID, user: M.User, party: str) -> M.CoachLink:
    column = M.CoachLink.athlete_user_id if party == 'athlete' else M.CoachLink.coach_user_id
    link = db.scalar(select(M.CoachLink).where(M.CoachLink.id == link_id, column == user.id))
    if link is None:
        raise HTTPException(status_code=404, detail='Связь не найдена')
    return link


@router.get('/coaches')
def search_coaches(search: str = Query(..., min_length=2, max_length=60),
                   user: M.User = Depends(athlete_only), db: Session = Depends(get_db)):
    """Only explicitly discoverable coaches with current PII consent."""
    needle=search.strip()
    if len(needle)<2:
        raise HTTPException(status_code=422, detail='Введите минимум два символа имени')
    needle=needle.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
    doc=documents()
    valid_coach_consent=(select(M.UserConsent.user_id).where(
        M.UserConsent.consent_type=='personal_data',
        M.UserConsent.document_version==doc['version'],
        M.UserConsent.document_hash==doc['personal_hash']))
    coaches=db.scalars(select(M.User).where(M.User.role=='coach',
        M.User.coach_discoverable.is_(True),
        M.User.display_name.ilike(f'%{needle}%', escape='\\'),
        M.User.id.in_(valid_coach_consent)).order_by(M.User.display_name).limit(15)).all()
    return [{'id':str(c.id),'full_name':c.display_name} for c in coaches]


@router.put('/coach/settings')
def coach_settings(data: CoachDiscoverabilityIn, request: Request,
                   user: M.User=Depends(coach_only), db:Session=Depends(get_db)):
    user.coach_discoverable=data.discoverable
    db.add(M.AuditEvent(user_id=user.id,event_type='coach.discoverability_changed',resource_type='user',
                        resource_id=str(user.id),ip_address=client_ip(request)[:45]))
    db.commit()
    return {'discoverable':user.coach_discoverable}


@router.get('/coach/settings')
def get_coach_settings(user: M.User=Depends(coach_only)):
    return {'discoverable':user.coach_discoverable}


@router.get('/my/coaches')
def my_coaches(user: M.User=Depends(athlete_only), db:Session=Depends(get_db)):
    links=db.scalars(select(M.CoachLink).where(M.CoachLink.athlete_user_id==user.id)
                     .order_by(M.CoachLink.created_at.desc())).all()
    return [as_link(link,'athlete') for link in links]


@router.post('/coach-links', status_code=201)
def request_coach(data: CoachLinkRequestIn, request:Request,
                  user: M.User=Depends(athlete_only), db:Session=Depends(get_db)):
    coach=db.get(M.User,data.coach_id)
    if coach is None or coach.role!='coach' or not coach.coach_discoverable or not has_consent(db,coach.id,'personal_data'):
        raise HTTPException(status_code=404,detail='Тренер не найден в поиске')
    if coach.id==user.id:
        raise HTTPException(status_code=403,detail='Нельзя отправить запрос самому себе')
    link=db.scalar(select(M.CoachLink).where(M.CoachLink.athlete_user_id==user.id,
                                             M.CoachLink.coach_user_id==coach.id))
    if link and link.status in ('pending','accepted'):
        raise HTTPException(status_code=409,detail='Запрос уже существует')
    if not link:
        active_count=db.scalar(select(func.count()).select_from(M.CoachLink).where(
            M.CoachLink.athlete_user_id==user.id,M.CoachLink.status=='pending'))
        if active_count>=5:
            raise HTTPException(status_code=429,detail='Одновременно можно отправить не более пяти запросов')
        link=M.CoachLink(athlete_user_id=user.id, coach_user_id=coach.id, status='pending')
        db.add(link)
    else:
        link.status='pending'
        link.share_trainings=False
        link.share_competitions=False
        link.responded_at=None
        link.created_at=datetime.now(timezone.utc)
    db.flush()
    permission_event(db,link,'requested',request)
    log_event(db,user,'coach.request_sent',link,request)
    db.commit()
    return as_link(link,'athlete')


@router.get('/coach/links')
def coach_links(user:M.User=Depends(coach_only), db:Session=Depends(get_db)):
    links=db.scalars(select(M.CoachLink).where(M.CoachLink.coach_user_id==user.id,
                      M.CoachLink.status.in_(['pending','accepted']))
                     .order_by(M.CoachLink.created_at.desc())).all()
    return [as_link(link,'coach') for link in links if has_consent(db,link.athlete_user_id,'personal_data')]


@router.post('/coach-links/{link_id}/respond')
def respond(link_id: UUID, data: CoachLinkResponseIn, request:Request,
            user:M.User=Depends(coach_only), db:Session=Depends(get_db)):
    link=own_link(db,link_id,user,'coach')
    if link.status!='pending':
        raise HTTPException(status_code=409,detail='Этот запрос уже обработан')
    link.status='accepted' if data.action=='accept' else 'declined'
    # No diary access is granted by accepting a request.
    link.share_trainings=False
    link.share_competitions=False
    link.responded_at=datetime.now(timezone.utc)
    permission_event(db,link,'accepted' if data.action=='accept' else 'declined',request)
    log_event(db,user,'coach.request_'+data.action,link,request)
    db.commit()
    return as_link(link,'coach')


@router.put('/coach-links/{link_id}/permissions')
def set_permissions(link_id:UUID,data:CoachLinkPermissionsIn,request:Request,
                    user:M.User=Depends(athlete_only),db:Session=Depends(get_db)):
    link=own_link(db,link_id,user,'athlete')
    if link.status!='accepted':
        raise HTTPException(status_code=409,detail='Сначала тренер должен принять запрос')
    link.share_trainings=data.share_trainings
    link.share_competitions=data.share_competitions
    permission_event(db,link,'permissions_changed',request)
    log_event(db,user,'coach.permissions_changed',link,request)
    db.commit()
    return as_link(link,'athlete')


@router.post('/coach-links/{link_id}/revoke')
def revoke_coach(link_id:UUID,request:Request,
                 user:M.User=Depends(athlete_only),db:Session=Depends(get_db)):
    link=own_link(db,link_id,user,'athlete')
    if link.status not in ('accepted','pending'):
        raise HTTPException(status_code=409,detail='Связь уже закрыта')
    link.status='revoked'
    link.share_trainings=False
    link.share_competitions=False
    permission_event(db,link,'revoked',request)
    log_event(db,user,'coach.access_revoked',link,request)
    db.commit()
    return as_link(link,'athlete')


@router.get('/my/coaches/{link_id}/permissions-history')
def my_permission_history(link_id:UUID,user:M.User=Depends(athlete_only),db:Session=Depends(get_db)):
    own_link(db,link_id,user,'athlete')
    events=db.scalars(select(M.CoachPermissionEvent).where(M.CoachPermissionEvent.link_id==link_id)
                      .order_by(M.CoachPermissionEvent.id.desc()).limit(100)).all()
    return [{'action':x.action,'share_trainings':x.share_trainings,
             'share_competitions':x.share_competitions,'at':x.occurred_at.isoformat()} for x in events]


def permitted_link(db:Session,user:M.User, athlete_user_id:UUID) -> M.CoachLink:
    link=db.scalar(select(M.CoachLink).where(M.CoachLink.coach_user_id==user.id,
                     M.CoachLink.athlete_user_id==athlete_user_id,M.CoachLink.status=='accepted'))
    if link is None or not (link.share_trainings or link.share_competitions):
        # Do not reveal whether the target user exists.
        raise HTTPException(status_code=404,detail='Спортсмен не найден среди доступных')
    if not has_consent(db,athlete_user_id,'personal_data'):
        raise HTTPException(status_code=404,detail='Спортсмен не найден среди доступных')
    return link


def coach_visible_records(db:Session,link:M.CoachLink,limit:int,activity_type:str|None=None):
    categories=[]
    if link.share_trainings: categories.append('training')
    if link.share_competitions: categories.append('competition')
    if activity_type is not None:
        categories=[activity_type]  # caller has already checked this scope
    athlete_id=db.scalar(select(M.Athlete.id).where(M.Athlete.user_id==link.athlete_user_id))
    if not athlete_id:
        return []
    return db.scalars(select(M.ActivityRecord).where(M.ActivityRecord.athlete_id==athlete_id,
           M.ActivityRecord.activity_type.in_(categories))
           .order_by(M.ActivityRecord.occurred_at.desc(),M.ActivityRecord.created_at.desc()).limit(limit)).unique().all()


def safe_activity(record:M.ActivityRecord):
    """Explicit projection: no athlete measurements, no heart rate metrics."""
    return {'id':str(record.id),'title':record.title,'activity_type':record.activity_type,
        'occurred_at':record.occurred_at.isoformat(), 'sport_name':record.sport_type.name if record.sport_type else '',
        'location':record.location,'duration_min':record.duration_min,'note':record.note,
        'exercises':[{'exercise_name':ex.exercise_name,'note':ex.note,
            'sets':[{'set_no':s.set_no,'repetitions':s.repetitions,
                     'weight_kg':s.weight_kg,'duration_sec':s.duration_sec,'distance_m':s.distance_m} for s in ex.sets]
            } for ex in record.exercises],
        'metrics':[{'metric_type':m.metric_type,'value':m.value,'unit':m.unit}
                   for m in record.metrics if m.metric_type!='avg_hr_bpm'],
        'competition_result':({'discipline':record.competition_result.discipline,
            'result_value':record.competition_result.result_value,'unit':record.competition_result.unit,
            'place':record.competition_result.place,'rank_name':record.competition_result.rank_name}
            if record.competition_result else None)}


@router.get('/coach/athletes/{athlete_user_id}/activities')
def coach_athlete_activities(athlete_user_id:UUID,activity_type:str|None=None,
                 limit:int=Query(60,ge=1,le=100),user:M.User=Depends(coach_only),db:Session=Depends(get_db)):
    link=permitted_link(db,user,athlete_user_id)
    allowed={'training':link.share_trainings,'competition':link.share_competitions}
    if activity_type is not None and (activity_type not in allowed or not allowed[activity_type]):
        raise HTTPException(status_code=403,detail='Нет разрешения на выбранный тип записей')
    records=coach_visible_records(db,link,limit,activity_type)
    return [safe_activity(r) for r in records]


@router.get('/coach/athletes/{athlete_user_id}/summary')
def coach_athlete_summary(athlete_user_id:UUID,user:M.User=Depends(coach_only),db:Session=Depends(get_db)):
    link=permitted_link(db,user,athlete_user_id)
    # Aggregate over all visible records, not only the UI's page limit.
    athlete_id=db.scalar(select(M.Athlete.id).where(M.Athlete.user_id==athlete_user_id))
    types=[]
    if link.share_trainings: types.append('training')
    if link.share_competitions: types.append('competition')
    records=db.scalars(select(M.ActivityRecord).where(M.ActivityRecord.athlete_id==athlete_id,
                        M.ActivityRecord.activity_type.in_(types))).all() if athlete_id else []
    return {'athlete_name':link.athlete_user.display_name, 'total_activities':len(records),
            'trainings':sum(r.activity_type=='training' for r in records),
            'competitions':sum(r.activity_type=='competition' for r in records),
            'share_trainings':link.share_trainings,'share_competitions':link.share_competitions}


def advice_link(db:Session,link_id:UUID,user:M.User) -> M.CoachLink:
    link=db.get(M.CoachLink,link_id)
    if link is None:
        raise HTTPException(status_code=404,detail='Связь не найдена')
    if user.role=='athlete' and link.athlete_user_id==user.id:
        return link
    if user.role=='coach' and link.coach_user_id==user.id and link.status=='accepted' \
       and (link.share_trainings or link.share_competitions) and has_consent(db,link.athlete_user_id,'personal_data'):
        return link
    raise HTTPException(status_code=404,detail='Связь не найдена')


@router.get('/coach-links/{link_id}/recommendations')
def list_recommendations(link_id:UUID,user:M.User=Depends(current_user),db:Session=Depends(get_db)):
    if not has_consent(db,user.id,'personal_data'):
        raise HTTPException(status_code=403,detail='Необходимо принять согласие')
    link=advice_link(db,link_id,user)
    recs=db.scalars(select(M.CoachRecommendation).where(M.CoachRecommendation.link_id==link.id)
                    .order_by(M.CoachRecommendation.created_at.desc()).limit(100)).all()
    return [{'id':str(r.id),'title':r.title,'body':r.body,'coach_name':link.coach_user.display_name,
             'created_at':r.created_at.isoformat()} for r in recs]


@router.post('/coach-links/{link_id}/recommendations',status_code=201)
def create_recommendation(link_id:UUID,data:CoachRecommendationIn,request:Request,
             user:M.User=Depends(coach_only),db:Session=Depends(get_db)):
    link=advice_link(db,link_id,user)
    if link.coach_user_id!=user.id:
        raise HTTPException(status_code=404,detail='Связь не найдена')
    record=M.CoachRecommendation(link_id=link.id,title=data.title,body=data.body)
    db.add(record)
    log_event(db,user,'coach.recommendation_added',link,request)
    db.commit()
    db.refresh(record)
    return {'id':str(record.id),'title':record.title,'body':record.body,
            'coach_name':user.display_name,'created_at':record.created_at.isoformat()}
