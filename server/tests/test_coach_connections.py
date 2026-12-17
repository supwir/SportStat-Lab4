"""Coach invitation/access E2E and IDOR tests; SQLite DB is isolated by test_api."""
from uuid import uuid4, UUID
from fastapi.testclient import TestClient
from sqlalchemy import select
from tests import test_api  # initializes TESTING + isolated SQLite before importing the app
from app.main import app
from app.database import SessionLocal
from app import models as M


def register(c,role,name,health=False):
    docs=c.get('/privacy/documents').json()
    r=c.post('/auth/register',json={'email':f'coachv05-{uuid4().hex}@example.com',
        'password':'SecurePass123!', 'full_name':name, 'role':role,
        'personal_data_consent':True,'health_data_consent':health,'consent_version':docs['version']})
    assert r.status_code==201,r.text
    return {'id':r.json()['user']['id'],'h':{'Authorization':'Bearer '+r.json()['access_token']}}


def coach_available(c,coach):
    res=c.put('/coach/settings',headers=coach['h'],json={'discoverable':True})
    assert res.status_code==200,res.text


def invite(c,athlete,coach):
    r=c.post('/coach-links',headers=athlete['h'],json={'coach_id':coach['id']})
    assert r.status_code==201,r.text
    return r.json()['id']


def approve(c,coach,link_id):
    r=c.post(f'/coach-links/{link_id}/respond',headers=coach['h'],json={'action':'accept'})
    assert r.status_code==200,r.text
    return r


def grant(c,athlete,link_id,trainings=True,competitions=False):
    return c.put(f'/coach-links/{link_id}/permissions',headers=athlete['h'],
        json={'share_trainings':trainings,'share_competitions':competitions})


def add_activity(c,athlete,typ='training',with_hr=False):
    payload={'activity_type':typ,'title': 'Личная тренировка' if typ=='training' else 'Личный старт',
        'sport_type_id':1,'occurred_at':'2026-12-10',
        'note':'Личная заметка спортсмена',
        'metrics':[{'metric_type':'distance_km','value':6},
                   *([{'metric_type':'avg_hr_bpm','value':148}] if with_hr else [])] if typ=='training' else [],
        'competition_result':{'discipline':'Бег 5 км','result_value':1200,'unit':'сек','place':4} if typ=='competition' else None}
    r=c.post('/activities',headers=athlete['h'],json=payload)
    assert r.status_code==201,r.text
    return r.json()


def test_coach_discovery_requires_opt_in_and_query():
    with TestClient(app) as c:
        athlete=register(c,'athlete','Спортсмен Ищет')
        coach=register(c,'coach','Мария Тренер Искать')
        q=c.get('/coaches',headers=athlete['h'],params={'search':'Мария'})
        assert q.status_code==200 and q.json()==[]
        assert c.get('/coaches',headers=athlete['h']).status_code==422
        assert c.get('/coaches',headers=coach['h'],params={'search':'Мария'}).status_code==403
        assert c.post('/coach-links',headers=athlete['h'],json={'coach_id':coach['id']}).status_code==404
        coach_available(c,coach)
        results=c.get('/coaches',headers=athlete['h'],params={'search':'Мария'}).json()
        assert any(p['id']==coach['id'] for p in results)
        assert not any('email' in p for p in results)
        c.put('/coach/settings',headers=coach['h'],json={'discoverable':False})
        assert c.get('/coaches',headers=athlete['h'],params={'search':'Мария'}).json()==[]


def test_pending_accepted_without_scope_does_not_grant_any_data():
    with TestClient(app) as c:
        athlete=register(c,'athlete','Атлет Отдельное Разрешение')
        coach=register(c,'coach','Виктор Тренер')
        other=register(c,'coach','Другой Тренер')
        coach_available(c,coach)
        link=invite(c,athlete,coach)
        assert c.get('/coach/links',headers=coach['h']).json()[0]['status']=='pending'
        assert c.get('/coach/links',headers=other['h']).json()==[]
        assert c.get(f'/coach/athletes/{athlete["id"]}/activities',headers=coach['h']).status_code==404
        assert grant(c,athlete,link).status_code==409
        assert c.post(f'/coach-links/{link}/respond',headers=other['h'],json={'action':'accept'}).status_code==404
        approve(c,coach,link)
        info=c.get('/coach/links',headers=coach['h']).json()[0]
        assert info['status']=='accepted' and info['share_trainings'] is False
        assert c.get(f'/coach/athletes/{athlete["id"]}/summary',headers=coach['h']).status_code==404
        assert c.get('/activities',headers=coach['h']).status_code==403
        assert c.get(f'/coach-links/{link}/recommendations',headers=coach['h']).status_code==404
        assert c.post(f'/coach-links/{link}/recommendations',headers=coach['h'],json={'title':'Хорошо','body':'Продолжай!'}).status_code==404


def test_separate_scopes_redact_health_and_other_users_idor():
    with TestClient(app) as c:
        athlete=register(c,'athlete','Алексей Бегун',health=True)
        another=register(c,'athlete','Чужой Спортсмен',health=True)
        coach=register(c,'coach','Елена Наставник')
        outsider=register(c,'coach','Посторонний Наставник')
        add_activity(c,athlete,'training',with_hr=True)
        add_activity(c,athlete,'competition')
        add_activity(c,another,'training',with_hr=True)
        coach_available(c,coach)
        link=invite(c,athlete,coach)
        approve(c,coach,link)
        assert grant(c,athlete,link,True,False).status_code==200
        r=c.get(f'/coach/athletes/{athlete["id"]}/activities',headers=coach['h'])
        assert r.status_code==200,r.text
        records=r.json()
        assert len(records)==1 and records[0]['activity_type']=='training'
        assert all(m['metric_type']!='avg_hr_bpm' for m in records[0]['metrics'])
        assert 'measurements' not in records[0]
        assert c.get(f'/coach/athletes/{athlete["id"]}/activities',headers=coach['h'],params={'activity_type':'competition'}).status_code==403
        assert c.get(f'/coach/athletes/{another["id"]}/activities',headers=coach['h']).status_code==404
        assert c.get(f'/coach/athletes/{athlete["id"]}/activities',headers=outsider['h']).status_code==404
        assert c.put(f'/coach-links/{link}/permissions',headers=coach['h'],json={'share_trainings':True,'share_competitions':True}).status_code==403
        assert grant(c,another,link).status_code==404
        assert grant(c,athlete,link,False,True).status_code==200
        records2=c.get(f'/coach/athletes/{athlete["id"]}/activities',headers=coach['h']).json()
        assert len(records2)==1 and records2[0]['activity_type']=='competition'
        summary=c.get(f'/coach/athletes/{athlete["id"]}/summary',headers=coach['h']).json()
        assert summary['competitions']==1 and summary['trainings']==0


def test_recommendations_revoke_and_permission_history():
    with TestClient(app) as c:
        athlete=register(c,'athlete','Анна Спортсмен')
        coach=register(c,'coach','Игорь Наставник')
        coach_available(c,coach)
        link=invite(c,athlete,coach)
        approve(c,coach,link)
        assert grant(c,athlete,link,True,True).status_code==200
        advice=c.post(f'/coach-links/{link}/recommendations',headers=coach['h'],
                      json={'title':'План на неделю','body':'Увеличивайте дистанцию постепенно.'})
        assert advice.status_code==201,advice.text
        assert c.get(f'/coach-links/{link}/recommendations',headers=athlete['h']).json()[0]['title']=='План на неделю'
        assert c.post(f'/coach-links/{link}/recommendations',headers=athlete['h'],json={'title':'Попытка','body':'Обойти роль'}).status_code==403
        assert c.post(f'/coach-links/{link}/recommendations',headers=coach['h'],json={'title':'x','body':'  '}).status_code==422
        revoke=c.post(f'/coach-links/{link}/revoke',headers=athlete['h'])
        assert revoke.status_code==200,revoke.text
        assert revoke.json()['status']=='revoked'
        assert c.get(f'/coach/athletes/{athlete["id"]}/activities',headers=coach['h']).status_code==404
        assert c.get(f'/coach-links/{link}/recommendations',headers=coach['h']).status_code==404
        assert c.get(f'/coach-links/{link}/recommendations',headers=athlete['h']).status_code==200
        assert c.get('/coach/links',headers=coach['h']).json()==[]
        h=c.get(f'/my/coaches/{link}/permissions-history',headers=athlete['h']).json()
        assert h[0]['action']=='revoked' and h[0]['share_trainings'] is False
        with SessionLocal() as db:
            entries=db.scalars(select(M.CoachPermissionEvent).where(M.CoachPermissionEvent.link_id==UUID(link))).all()
            assert len(entries)>=4
            assert db.scalar(select(M.AuditEvent).where(M.AuditEvent.event_type=='coach.access_revoked'))


def test_declined_request_may_be_resubmitted_but_not_automatically_regranted():
    with TestClient(app) as c:
        athlete=register(c,'athlete','Марк Участник')
        coach=register(c,'coach','Олег Тренер')
        coach_available(c,coach)
        link=invite(c,athlete,coach)
        assert c.post('/coach-links',headers=athlete['h'],json={'coach_id':coach['id']}).status_code==409
        reject=c.post(f'/coach-links/{link}/respond',headers=coach['h'],json={'action':'decline'})
        assert reject.status_code==200 and reject.json()['status']=='declined'
        repeat=invite(c,athlete,coach)
        assert repeat==link
        approve(c,coach,repeat)
        assert grant(c,athlete,link,True,False).status_code==200
        c.post(f'/coach-links/{link}/revoke',headers=athlete['h'])
        new_link=invite(c,athlete,coach)
        assert new_link==link
        assert c.get(f'/coach/athletes/{athlete["id"]}/activities',headers=coach['h']).status_code==404
        assert c.post(f'/coach-links/{link}/respond',headers=coach['h'],json={'action':'accept'}).status_code==200
        assert c.get(f'/coach/athletes/{athlete["id"]}/activities',headers=coach['h']).status_code==404


def test_account_deletion_cascades_through_connections_but_preserves_audit():
    with TestClient(app) as c:
        athlete=register(c,'athlete','Удаляемый Спортсмен')
        coach=register(c,'coach','Тренер Сохранится')
        coach_available(c,coach)
        link=invite(c,athlete,coach)
        approve(c,coach,link)
        assert grant(c,athlete,link,True,False).status_code==200
        assert c.post(f'/coach-links/{link}/recommendations',headers=coach['h'],
                      json={'title':'Совет','body':'Сохранить документ'}).status_code==201
        with SessionLocal() as db:
            assert db.get(M.CoachLink,UUID(link))
            assert db.scalars(select(M.CoachPermissionEvent).where(M.CoachPermissionEvent.link_id==UUID(link))).all()
        response=c.request('DELETE','/auth/account',headers=athlete['h'],json={'password':'SecurePass123!'})
        assert response.status_code==204,response.text
        with SessionLocal() as db:
            assert db.get(M.CoachLink,UUID(link)) is None
            assert not db.scalars(select(M.CoachRecommendation).where(M.CoachRecommendation.link_id==UUID(link))).all()
            assert not db.scalars(select(M.CoachPermissionEvent).where(M.CoachPermissionEvent.link_id==UUID(link))).all()
            assert db.scalar(select(M.AuditEvent).where(M.AuditEvent.event_type=='auth.account_deleted'))
        assert c.get('/coach/links',headers=coach['h']).status_code==200
