"""SportStat v0.1. Personal training and competition diary (FastAPI + SQLAlchemy)."""
import csv
import hashlib
import io
import os
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from uuid import UUID
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .database import Base, engine, get_db, SessionLocal
from . import models as M
from .schemas import RegisterIn, LoginIn, ProfileIn, MeasurementIn, ActivityIn, TokenOut, RefreshIn, DeleteAccountIn, ConsentAcceptIn
from .privacy import documents, save_consent, has_consent, ensure_health
from .security import current_user, hash_password, verify_password, make_token, decode_claims, verified_token_user, require_admin, validate_production_settings
from .web_security import client_ip, check_login_attempts, record_failure, clear_failures, set_auth_cookies, clear_auth_cookies, require_cookie_csrf

SPORT_NAMES = [('Бег', 'км'), ('Силовая подготовка', 'кг'), ('Плавание', 'м'), ('Велоспорт', 'км'), ('Футбол', 'мин'), ('Лыжные гонки', 'км'), ('Другое', '')]
METRIC_UNITS = {'distance_km':'км', 'duration_min':'мин', 'avg_hr_bpm':'уд/мин', 'calories_kcal':'ккал', 'pace_min_km':'мин/км', 'elevation_m':'м'}
MEASUREMENT_UNITS = {'weight_kg':'кг', 'height_cm':'см', 'resting_hr_bpm':'уд/мин'}


def seed_database(db: Session):
    if not db.scalar(select(func.count()).select_from(M.SportType)):
        db.add_all([M.SportType(name=name, measurement_unit=unit) for name, unit in SPORT_NAMES]); db.flush()
    sports = {s.name:s.id for s in db.scalars(select(M.SportType)).all()}
    if not db.scalar(select(func.count()).select_from(M.ExerciseCatalog)):
        names = [('Приседания со штангой','Силовая подготовка','Ноги'), ('Жим лёжа','Силовая подготовка','Грудь'), ('Становая тяга','Силовая подготовка','Спина'), ('Подтягивания','Силовая подготовка','Спина'), ('Планка','Силовая подготовка','Кор'), ('Бег на дорожке','Бег','Кардио'), ('Интервальный бег','Бег','Кардио'), ('Плавание кролем','Плавание','Кардио')]
        db.add_all([M.ExerciseCatalog(name=n, sport_type_id=sports[s], muscle_group=g) for n,s,g in names]); db.flush()
    if os.getenv('SEED_DEMO','false').lower() not in ('1','true','yes'):
        db.commit(); return
    if db.scalar(select(M.User).where(M.User.email=='demo@sportstat.example.com')):
        db.commit(); return
    user = M.User(email='demo@sportstat.example.com', password_hash=hash_password('Demo12345!'), role='athlete')
    athlete = M.Athlete(full_name='Иван Петров', sport_type_id=sports['Бег'], about='Готовлюсь улучшить результат на 5 км.')
    user.athlete=athlete
    db.add(user); db.flush()
    today=date.today()
    for days, typ, val, unit in [(35,'weight_kg',75.2,'кг'),(15,'weight_kg',74.0,'кг'),(0,'weight_kg',73.4,'кг'),(0,'height_cm',182,'см'),(0,'resting_hr_bpm',58,'уд/мин')]:
        db.add(M.AthleteMeasurement(athlete_id=athlete.id, measured_at=datetime.combine(today-timedelta(days=days),datetime.min.time(),timezone.utc), metric_type=typ,value=val,unit=unit))
    strength=M.ActivityRecord(athlete_id=athlete.id,sport_type_id=sports['Силовая подготовка'],activity_type='training', occurred_at=today-timedelta(days=2),title='Силовая тренировка',duration_min=75,location='Тренажёрный зал',note='Хорошее самочувствие после разминки')
    strength.exercises=[
        M.TrainingExercise(exercise_name='Приседания со штангой',order_no=1,sets=[M.ExerciseSet(set_no=i,repetitions=8,weight_kg=60) for i in range(1,5)]),
        M.TrainingExercise(exercise_name='Жим лёжа',order_no=2,sets=[M.ExerciseSet(set_no=i,repetitions=10,weight_kg=45) for i in range(1,4)]),
        M.TrainingExercise(exercise_name='Планка',order_no=3,sets=[M.ExerciseSet(set_no=i,duration_sec=60) for i in range(1,4)])
    ]
    strength.metrics=[M.TrainingMetric(metric_type='avg_hr_bpm',value=136,unit='уд/мин'),M.TrainingMetric(metric_type='calories_kcal',value=420,unit='ккал')]
    running=M.ActivityRecord(athlete_id=athlete.id,sport_type_id=sports['Бег'],activity_type='training',occurred_at=today-timedelta(days=6),title='Бег на выносливость',duration_min=34,location='Парк',note='Спокойный темп')
    running.metrics=[M.TrainingMetric(metric_type='distance_km',value=6.2,unit='км'),M.TrainingMetric(metric_type='duration_min',value=34,unit='мин'),M.TrainingMetric(metric_type='avg_hr_bpm',value=148,unit='уд/мин')]
    running2=M.ActivityRecord(athlete_id=athlete.id,sport_type_id=sports['Бег'],activity_type='training',occurred_at=today-timedelta(days=14),title='Темповый бег',duration_min=30,location='Стадион')
    running2.metrics=[M.TrainingMetric(metric_type='distance_km',value=5.0,unit='км'),M.TrainingMetric(metric_type='duration_min',value=30,unit='мин'),M.TrainingMetric(metric_type='avg_hr_bpm',value=154,unit='уд/мин')]
    comp=M.ActivityRecord(athlete_id=athlete.id,sport_type_id=sports['Бег'],activity_type='competition',occurred_at=today-timedelta(days=10),title='Осенний забег 5 км',location='Городской стадион')
    comp.competition_result=M.CompetitionResult(discipline='Бег 5 км',result_value=22*60+41,unit='сек',place=8)
    db.add_all([strength,running,running2,comp]); db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_production_settings()
    if os.getenv('APP_ENV','development').lower()=='production':
        op=documents()['operator']
        if any('НЕ УКАЗАН' in x for x in op.values()):
            raise RuntimeError('Fill PD_OPERATOR_NAME, PD_OPERATOR_ADDRESS, PD_OPERATOR_EMAIL before production')
    # Enforce SQL least privilege when security compose or production is in use.
    if os.getenv('REQUIRE_DB_LEAST_PRIVILEGE','false').lower()=='true':
        # The test suite creates an isolated SQLite database in-process.  The
        # runtime privilege queries below are PostgreSQL-only; never execute
        # them against SQLite.  In a non-test (or production) run, fail closed
        # rather than silently accepting a non-PostgreSQL database.
        is_isolated_sqlite_test = (
            engine.dialect.name == 'sqlite'
            and os.getenv('TESTING', '').lower() == 'true'
            and os.getenv('APP_ENV', 'development').lower() != 'production'
        )
        if not is_isolated_sqlite_test:
            if engine.dialect.name != 'postgresql':
                raise RuntimeError('Least-privilege mode requires PostgreSQL')
            from sqlalchemy import text
            with engine.connect() as conn:
                role = conn.execute(text('SELECT current_user')).scalar()
                can_delete = conn.execute(text("SELECT has_table_privilege(current_user, 'audit_events', 'DELETE')")).scalar()
                can_update = conn.execute(text("SELECT has_table_privilege(current_user, 'audit_events', 'UPDATE')")).scalar()
                can_truncate = conn.execute(text("SELECT has_table_privilege(current_user, 'audit_events', 'TRUNCATE')")).scalar()
                if role != 'sportstat_runtime' or can_delete or can_update or can_truncate:
                    raise RuntimeError('Insecure PostgreSQL runtime grants: must use the restricted audit role')
    # Docker entrypoint applies Alembic before starting the API.
    # Isolated SQLite unit tests use create_all only for their ephemeral database.
    if os.getenv('TESTING') == 'true':
        Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_database(db)
    yield

app=FastAPI(title='SportStat API', version='0.5.0', description='Личный дневник уже состоявшихся тренировок и соревнований', lifespan=lifespan)
allowed_origins=os.getenv('CORS_ORIGINS','http://localhost:5173,http://127.0.0.1:5173').split(',')
app.add_middleware(CORSMiddleware, allow_origins=allowed_origins, allow_credentials=False, allow_methods=['GET','POST','PUT','DELETE'], allow_headers=['Authorization','Content-Type','X-CSRF-Token'])


@app.middleware('http')
async def privacy_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['X-Frame-Options'] = 'DENY'
    if request.url.path.startswith(('/auth','/privacy','/profile','/activities','/measurements','/stats','/admin','/coach')):
        response.headers['Cache-Control'] = 'no-store'
    return response


@app.exception_handler(HTTPException)
async def handle_http_error(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={'error': str(exc.detail), 'detail': exc.detail}, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError):
    # Do not expose submitted values (passwords/tokens may be present).
    problems = [{'loc': list(e.get('loc', [])), 'msg': str(e.get('msg','Invalid input'))} for e in exc.errors()]
    return JSONResponse(status_code=422, content={'error':'Ошибка валидации запроса', 'detail': problems})


def audit(db: Session, event_type: str, user: M.User | None = None, resource_type: str = '', resource_id: str = '', ip: str = ''):
    db.add(M.AuditEvent(user_id=user.id if user else None, event_type=event_type,
                        resource_type=resource_type, resource_id=str(resource_id)[:80],ip_address=ip[:45]))


def require_data_consent(user: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not has_consent(db,user.id,'personal_data'):
        raise HTTPException(status_code=403,detail='Необходимо принять отдельное согласие на обработку персональных данных')
    return user


def get_athlete(user:M.User):
    if not user.athlete:
        raise HTTPException(status_code=403,detail='Профиль спортсмена не найден')
    return user.athlete


def user_out(user: M.User):
    return {'id':str(user.id),'email':user.email,'role':user.role,'full_name':user.display_name or (user.athlete.full_name if user.athlete else '')}


def auth_out(user:M.User,response:Response):
    refresh=make_token(user,'refresh')
    set_auth_cookies(response,refresh)
    # Never expose long-lived browser refresh credentials to JS. Isolated legacy
    # API tests deliberately opt into a response field for compatibility.
    return {'access_token':make_token(user),
            'refresh_token':refresh if os.getenv('TESTING')=='true' else None,
            'token_type':'bearer','user':user_out(user)}


def activity_to_dict(a:M.ActivityRecord, include_health:bool=True):
    return {
        'id':str(a.id),'activity_type':a.activity_type,'occurred_at':a.occurred_at.isoformat(),
        'title':a.title,'sport_type_id':a.sport_type_id,'sport_name':a.sport_type.name if a.sport_type else '',
        'note':a.note,'location':a.location,'duration_min':a.duration_min,
        'exercises':[{'id':ex.id,'exercise_name':ex.exercise_name,'note':ex.note,
          'sets':[{'id':s.id,'set_no':s.set_no,'repetitions':s.repetitions,'weight_kg':s.weight_kg,'duration_sec':s.duration_sec,'distance_m':s.distance_m} for s in ex.sets]} for ex in a.exercises],
        'metrics':[{'id':m.id,'metric_type':m.metric_type,'value':m.value,'unit':m.unit,'source':m.source} for m in a.metrics if include_health or m.metric_type!='avg_hr_bpm'],
        'competition_result':({'discipline':a.competition_result.discipline,'result_value':a.competition_result.result_value,'unit':a.competition_result.unit,'place':a.competition_result.place,'rank_name':a.competition_result.rank_name} if a.competition_result else None)
    }


def find_activity(db:Session, athlete:M.Athlete, activity_id:UUID):
    a=db.get(M.ActivityRecord,activity_id)
    if a is None or a.athlete_id!=athlete.id:
        raise HTTPException(status_code=404,detail='Запись не найдена')
    return a


def replace_details(a:M.ActivityRecord, payload:ActivityIn):
    a.activity_type=payload.activity_type
    a.sport_type_id=payload.sport_type_id
    a.occurred_at=payload.occurred_at
    a.title=payload.title
    a.note=payload.note
    a.location=payload.location
    a.duration_min=payload.duration_min
    a.exercises.clear()
    a.metrics.clear()
    if payload.activity_type=='training':
        a.competition_result=None
        for i, ex in enumerate(payload.exercises,1):
            a.exercises.append(M.TrainingExercise(exercise_name=ex.exercise_name,order_no=i,note=ex.note,sets=[M.ExerciseSet(set_no=j,repetitions=s.repetitions,weight_kg=s.weight_kg,duration_sec=s.duration_sec,distance_m=s.distance_m) for j,s in enumerate(ex.sets,1)]))
        for m in payload.metrics:
            a.metrics.append(M.TrainingMetric(metric_type=m.metric_type,value=m.value,unit=METRIC_UNITS[m.metric_type],source='manual'))
    else:
        cr=payload.competition_result
        if a.competition_result is None:
            a.competition_result=M.CompetitionResult(discipline=cr.discipline,result_value=cr.result_value,unit=cr.unit,place=cr.place,rank_name=cr.rank_name)
        else:
            a.competition_result.discipline=cr.discipline
            a.competition_result.result_value=cr.result_value
            a.competition_result.unit=cr.unit
            a.competition_result.place=cr.place
            a.competition_result.rank_name=cr.rank_name


@app.get('/health')
def health():
    return {'status':'ok','service':'SportStat API','version':'0.5.0'}

@app.post('/auth/register',status_code=201,response_model=TokenOut)
def register(data:RegisterIn,request:Request,response:Response,db:Session=Depends(get_db)):
    email=data.email.lower().strip()
    if db.scalar(select(M.User).where(M.User.email==email)):
        raise HTTPException(status_code=409,detail='Этот email уже зарегистрирован')
    if data.consent_version != documents()['version']:
        raise HTTPException(status_code=409,detail='Текст согласия изменился. Обновите страницу регистрации')
    user=M.User(email=email,password_hash=hash_password(data.password),role=data.role,display_name=data.full_name)
    if data.role=='athlete':
        user.athlete=M.Athlete(full_name=data.full_name)
    db.add(user);db.flush()
    save_consent(db,user,'personal_data',client_ip(request))
    if data.role=='athlete' and data.health_data_consent:
        save_consent(db,user,'health_data',client_ip(request))
    audit(db,'auth.register',user,'user',str(user.id),client_ip(request));db.commit();db.refresh(user)
    return auth_out(user,response)

@app.get('/privacy/documents')
def privacy_documents():
    return documents()


@app.get('/privacy/status')
def privacy_status(user:M.User=Depends(current_user),db:Session=Depends(get_db)):
    return {'personal_data':has_consent(db,user.id,'personal_data'),
            'health_data':has_consent(db,user.id,'health_data'),
            'version':documents()['version']}


@app.post('/privacy/accept')
def privacy_accept(data:ConsentAcceptIn,request:Request,user:M.User=Depends(current_user),db:Session=Depends(get_db)):
    if not data.accepted:
        raise HTTPException(status_code=422,detail='Нельзя сохранить согласие без явного подтверждения')
    if data.consent_version != documents()['version']:
        raise HTTPException(status_code=409,detail='Редакция документа изменилась. Перечитайте согласие')
    save_consent(db,user,data.consent_type,client_ip(request))
    audit(db,'privacy.consent_accepted',user,'consent',data.consent_type,client_ip(request))
    db.commit()
    return privacy_status(user,db)


@app.get('/coach/overview')
def coach_overview(user:M.User=Depends(require_data_consent), db:Session=Depends(get_db)):
    if user.role != 'coach':
        raise HTTPException(status_code=403,detail='Только для тренера')
    links=db.scalars(select(M.CoachLink).where(M.CoachLink.coach_user_id==user.id, M.CoachLink.status=='accepted')).all()
    return {'full_name':user.display_name,'athletes':[{'user_id':str(link.athlete_user_id), 'name':link.athlete_user.display_name,'share_trainings':link.share_trainings, 'share_competitions':link.share_competitions} for link in links if has_consent(db,link.athlete_user_id,'personal_data')],
            'message':'Для просмотра записей требуется отдельное разрешение спортсмена. Показатели здоровья не передаются.'}


@app.post('/auth/login',response_model=TokenOut)
def login(data:LoginIn,request:Request,response:Response,db:Session=Depends(get_db)):
    check_login_attempts(data.email,request)
    user=db.scalar(select(M.User).where(M.User.email==data.email.lower().strip()))
    if not user or not verify_password(data.password,user.password_hash):
        record_failure(data.email,request)
        audit(db,'auth.login_failed',ip=client_ip(request))
        db.commit()
        raise HTTPException(status_code=401,detail='Неверный email или пароль')
    clear_failures(data.email,request)
    audit(db,'auth.login_success',user,'user',str(user.id),client_ip(request))
    db.commit()
    return auth_out(user,response)

@app.post('/auth/refresh', response_model=TokenOut)
def refresh_token(request:Request,response:Response,data:RefreshIn | None = None,db:Session=Depends(get_db)):
    cookie=request.cookies.get('sportstat_refresh')
    raw=data.refresh_token if data is not None else cookie
    if not raw:
        raise HTTPException(status_code=401,detail='Сессия истекла, войдите снова')
    claims=decode_claims(raw, 'refresh')
    if data is None:  # browser cookie flow: SameSite + CSRF double-submit
        require_cookie_csrf(request,claims)
    user=verified_token_user(db,raw,'refresh')
    audit(db,'auth.token_refresh',user,'user',str(user.id),client_ip(request))
    db.commit()
    return auth_out(user,response)


@app.post('/auth/logout',status_code=204)
def logout(request:Request,response:Response,db:Session=Depends(get_db)):
    raw=request.cookies.get('sportstat_refresh')
    if raw:
        claims=decode_claims(raw,'refresh')
        require_cookie_csrf(request,claims)
        user=verified_token_user(db,raw,'refresh')
        user.token_version+=1  # revoke prior access AND refresh tokens
        audit(db,'auth.logout',user,'user',str(user.id),client_ip(request))
        db.commit()
    clear_auth_cookies(response)


@app.delete('/auth/account',status_code=204)
def delete_account(data: DeleteAccountIn, response: Response, user: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=403, detail='Неверный пароль')
    db.add(M.AuditEvent(user_id=None,event_type='auth.account_deleted',resource_type='user'))
    db.delete(user)
    db.commit()
    clear_auth_cookies(response)


@app.get('/admin/users')
def admin_list_users(admin: M.User = Depends(require_admin), db: Session = Depends(get_db)):
    return [{'id':str(x.id),'role':x.role,'email':x.email} for x in db.scalars(select(M.User).order_by(M.User.created_at.desc()).limit(100)).all()]


@app.get('/admin/audit')
def admin_audit(admin: M.User = Depends(require_admin), db: Session = Depends(get_db)):
    events=db.scalars(select(M.AuditEvent).order_by(M.AuditEvent.id.desc()).limit(100)).all()
    return [{'id':x.id,'event_type':x.event_type,'user_id':str(x.user_id) if x.user_id else None,
             'resource_type':x.resource_type,'resource_id':x.resource_id,'created_at':x.created_at.isoformat()} for x in events]


@app.get('/auth/me')
def me(user:M.User=Depends(current_user)):
    return user_out(user)

@app.get('/sports')
def sports(db:Session=Depends(get_db)):
    return [{'id':s.id,'name':s.name,'unit':s.measurement_unit} for s in db.scalars(select(M.SportType).order_by(M.SportType.id)).all()]

@app.get('/exercises')
def exercises(sport_type_id:int|None=None,search:str='',db:Session=Depends(get_db)):
    query=select(M.ExerciseCatalog)
    if sport_type_id: query=query.where(M.ExerciseCatalog.sport_type_id==sport_type_id)
    if search: query=query.where(M.ExerciseCatalog.name.ilike(f'%{search[:60]}%'))
    return [{'id':e.id,'name':e.name,'muscle_group':e.muscle_group,'sport_type_id':e.sport_type_id} for e in db.scalars(query.limit(100)).all()]

@app.get('/privacy/history')
def privacy_history(user:M.User=Depends(require_data_consent),db:Session=Depends(get_db)):
    records=db.scalars(select(M.UserConsent).where(M.UserConsent.user_id==user.id).order_by(M.UserConsent.accepted_at.desc())).all()
    return [{'consent_type':x.consent_type,'document_version':x.document_version,'accepted_at':x.accepted_at.isoformat()} for x in records]


@app.post('/privacy/withdraw-health')
def withdraw_health(user:M.User=Depends(require_data_consent),db:Session=Depends(get_db)):
    athlete=get_athlete(user)
    # Delete the explicitly covered physiologic measurements from the live database.
    from sqlalchemy import delete
    db.execute(delete(M.AthleteMeasurement).where(M.AthleteMeasurement.athlete_id==athlete.id))
    own_activities=select(M.ActivityRecord.id).where(M.ActivityRecord.athlete_id==athlete.id)
    db.execute(delete(M.TrainingMetric).where(M.TrainingMetric.activity_id.in_(own_activities),M.TrainingMetric.metric_type=='avg_hr_bpm'))
    db.execute(delete(M.UserConsent).where(M.UserConsent.user_id==user.id,M.UserConsent.consent_type=='health_data'))
    audit(db,'privacy.health_withdrawn',user,'user',str(user.id))
    db.commit()
    return {'status':'withdrawn','health_data':False}


@app.get('/profile')
def get_profile(user:M.User=Depends(require_data_consent),db:Session=Depends(get_db)):
    a=get_athlete(user)
    measurements = [measurement_to_dict(m) for m in db.scalars(select(M.AthleteMeasurement).where(M.AthleteMeasurement.athlete_id==a.id).order_by(M.AthleteMeasurement.measured_at.desc()).limit(150)).all()] if has_consent(db,user.id,'health_data') else []
    return {'full_name':a.full_name,'birth_date':a.birth_date,'sport_type_id':a.sport_type_id,'about':a.about,
            'email':user.email,'role':user.role,'measurements':measurements}

@app.put('/profile')
def put_profile(data:ProfileIn,user:M.User=Depends(require_data_consent),db:Session=Depends(get_db)):
    a=get_athlete(user)
    if data.sport_type_id is not None and not db.get(M.SportType,data.sport_type_id):
        raise HTTPException(status_code=422,detail='Неизвестный вид спорта')
    a.full_name=data.full_name;user.display_name=data.full_name;a.birth_date=data.birth_date;a.sport_type_id=data.sport_type_id;a.about=data.about
    audit(db,'profile.updated',user,'athlete',str(a.id))
    db.commit()
    return {'status':'ok'}


def measurement_to_dict(m:M.AthleteMeasurement):
    return {'id':m.id,'metric_type':m.metric_type,'value':m.value,'unit':m.unit,'measured_at':m.measured_at.isoformat()}

@app.post('/measurements',status_code=201)
def add_measurement(data:MeasurementIn,user:M.User=Depends(require_data_consent),db:Session=Depends(get_db)):
    athlete=get_athlete(user)
    ensure_health(db,user)
    db.add(M.AthleteMeasurement(athlete_id=athlete.id,metric_type=data.metric_type,value=data.value,unit=MEASUREMENT_UNITS[data.metric_type],measured_at=data.measured_at or datetime.now(timezone.utc)))
    audit(db,'measurement.created',user,'athlete',str(athlete.id))
    db.commit()
    return {'status':'created'}

@app.get('/activities')
def list_activities(activity_type:str|None=None,limit:int=Query(100,ge=1,le=500),user:M.User=Depends(require_data_consent),db:Session=Depends(get_db)):
    a=get_athlete(user)
    q=select(M.ActivityRecord).where(M.ActivityRecord.athlete_id==a.id)
    if activity_type:
        if activity_type not in ('training','competition'):
            raise HTTPException(status_code=422,detail='Неизвестный тип активности')
        q=q.where(M.ActivityRecord.activity_type==activity_type)
    records=db.scalars(q.order_by(M.ActivityRecord.occurred_at.desc(),M.ActivityRecord.created_at.desc()).limit(limit)).unique().all()
    return [activity_to_dict(x,has_consent(db,user.id,'health_data')) for x in records]

@app.post('/activities',status_code=201)
def create_activity(data:ActivityIn,user:M.User=Depends(require_data_consent),db:Session=Depends(get_db)):
    athlete=get_athlete(user)
    if not db.get(M.SportType,data.sport_type_id):
        raise HTTPException(status_code=422,detail='Выбранный вид спорта не существует')
    if any(m.metric_type=='avg_hr_bpm' for m in data.metrics):
        ensure_health(db,user)
    a=M.ActivityRecord(athlete_id=athlete.id,sport_type_id=data.sport_type_id,activity_type=data.activity_type,occurred_at=data.occurred_at,title=data.title)
    replace_details(a,data)
    db.add(a);db.flush();audit(db,'activity.created',user,'activity',str(a.id));db.commit();db.refresh(a)
    return activity_to_dict(a,has_consent(db,user.id,'health_data'))

@app.get('/activities/{activity_id}')
def get_activity(activity_id:UUID,user:M.User=Depends(require_data_consent),db:Session=Depends(get_db)):
    return activity_to_dict(find_activity(db,get_athlete(user),activity_id),has_consent(db,user.id,'health_data'))

@app.put('/activities/{activity_id}')
def update_activity(activity_id:UUID,data:ActivityIn,user:M.User=Depends(require_data_consent),db:Session=Depends(get_db)):
    a=find_activity(db,get_athlete(user),activity_id)
    if not db.get(M.SportType,data.sport_type_id):
        raise HTTPException(status_code=422,detail='Выбранный вид спорта не существует')
    if any(m.metric_type=='avg_hr_bpm' for m in data.metrics):
        ensure_health(db,user)
    # Existing CSV imports are invalid after editing the full activity payload.
    a.imports.clear()
    replace_details(a,data)
    audit(db,'activity.updated',user,'activity',str(a.id))
    db.commit();db.refresh(a)
    return activity_to_dict(a,has_consent(db,user.id,'health_data'))

@app.delete('/activities/{activity_id}',status_code=204)
def delete_activity(activity_id:UUID,user:M.User=Depends(require_data_consent),db:Session=Depends(get_db)):
    a=find_activity(db,get_athlete(user),activity_id)
    audit(db,'activity.deleted',user,'activity',str(a.id))
    db.delete(a);db.commit()


@app.post('/imports/csv')
async def import_csv(activity_id:UUID=Form(...),file:UploadFile=File(...),user:M.User=Depends(require_data_consent),db:Session=Depends(get_db)):
    a=find_activity(db,get_athlete(user),activity_id)
    if not (file.filename or '').lower().endswith('.csv'):
        raise HTTPException(status_code=422,detail='Нужен файл с расширением .csv')
    raw=await file.read(1024*1024+1)
    if len(raw)>1024*1024:
        raise HTTPException(status_code=413,detail='CSV больше 1 МБ')
    signature=hashlib.sha256(raw).hexdigest()
    extid=f'{a.id}:{signature}'
    duplicate=db.scalar(select(M.ImportRecord).where(M.ImportRecord.activity_id==a.id,M.ImportRecord.source_type=='csv',M.ImportRecord.external_id==extid))
    if duplicate:
        raise HTTPException(status_code=409,detail='Этот файл уже импортирован в запись')
    try:
        reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
        rows=list(reader)
        if not rows or len(rows)>500: raise ValueError('CSV должен содержать от 1 до 500 строк')
        if a.activity_type=='training':
            if not {'metric_type','value'}.issubset(reader.fieldnames or []): raise ValueError('Заголовки: metric_type,value')
            parsed=[]
            for row in rows:
                name=row['metric_type'].strip()
                if name not in METRIC_UNITS: raise ValueError(f'Неизвестная метрика: {name}')
                if name=='avg_hr_bpm': ensure_health(db,user)
                value=float(row['value'])
                if not (0<=value<=1000000): raise ValueError('Значение метрики вне диапазона')
                parsed.append((name,value))
            for name,value in parsed:
                # One metric of each type per activity, independent of import source.
                found=next((m for m in a.metrics if m.metric_type==name),None)
                if found: found.value=value;found.unit=METRIC_UNITS[name];found.source='csv'
                else: a.metrics.append(M.TrainingMetric(metric_type=name,value=value,unit=METRIC_UNITS[name],source='csv'))
            added=len(parsed)
        else:
            if len(rows)!=1: raise ValueError('CSV соревнования должен содержать одну строку')
            if not {'discipline','result_value','unit'}.issubset(reader.fieldnames or []): raise ValueError('Заголовки: discipline,result_value,unit,place')
            r=rows[0]
            discipline=r['discipline'].strip()
            result_value=float(r['result_value'])
            unit=r['unit'].strip()
            place=int(r['place']) if r.get('place') else None
            if not discipline or len(discipline)>100 or result_value<0 or unit not in ('сек','мин','м','км','кг','очки','повт.') or (place is not None and place<1): raise ValueError('Недопустимые поля результата соревнования')
            if a.competition_result is None: a.competition_result=M.CompetitionResult(discipline=discipline,result_value=result_value,unit=unit,place=place)
            else:
                a.competition_result.discipline=discipline;a.competition_result.result_value=result_value;a.competition_result.unit=unit;a.competition_result.place=place
            added=1
    except (UnicodeDecodeError,TypeError,ValueError,KeyError,OverflowError) as exc:
        raise HTTPException(status_code=422,detail=f'Ошибка CSV: {exc}')
    db.add(M.ImportRecord(athlete_id=a.athlete_id,activity_id=a.id,source_type='csv',external_id=extid,status='done'))
    audit(db,'activity.csv_imported',user,'activity',str(a.id))
    db.commit()
    return {'status':'imported','rows':added,'activity_id':str(a.id)}


@app.get('/stats/overview')
def stats_overview(user:M.User=Depends(require_data_consent),db:Session=Depends(get_db)):
    athlete=get_athlete(user)
    records=db.scalars(select(M.ActivityRecord).where(M.ActivityRecord.athlete_id==athlete.id).order_by(M.ActivityRecord.occurred_at.desc())).all()
    week_start=date.today()-timedelta(days=6)
    week=[r for r in records if r.occurred_at>=week_start]
    trainings=[r for r in records if r.activity_type=='training']
    comps=[r for r in records if r.activity_type=='competition']
    distance=sum(next((m.value for m in r.metrics if m.metric_type=='distance_km'),0) for r in week)
    duration=sum(r.duration_min or next((m.value for m in r.metrics if m.metric_type=='duration_min'),0) for r in week)
    results=[]
    for r in comps:
        if r.competition_result:
            results.append({'title':r.title,'discipline':r.competition_result.discipline,'value':r.competition_result.result_value,'unit':r.competition_result.unit,'place':r.competition_result.place,'date':r.occurred_at.isoformat()})
    return {'total_activities':len(records),'trainings':len(trainings),'competitions':len(comps),
            'week_sessions':len(week),'week_distance_km':round(distance,2),'week_duration_min':round(duration,1),
            'best_competition':next((x for x in results if x['place'] is not None),results[0] if results else None),
            'recent_results':results[:5]}

@app.get('/stats/trends')
def stats_trends(metric_type:str='distance_km',user:M.User=Depends(require_data_consent),db:Session=Depends(get_db)):
    athlete=get_athlete(user)
    if metric_type in MEASUREMENT_UNITS:
        ensure_health(db,user)
        ms=db.scalars(select(M.AthleteMeasurement).where(M.AthleteMeasurement.athlete_id==athlete.id,M.AthleteMeasurement.metric_type==metric_type).order_by(M.AthleteMeasurement.measured_at)).all()
        return [{'date':m.measured_at.date().isoformat(),'value':m.value,'unit':m.unit} for m in ms][-60:]
    if metric_type not in METRIC_UNITS:
        raise HTTPException(status_code=422,detail='Неизвестная метрика')
    records=db.scalars(select(M.ActivityRecord).where(M.ActivityRecord.athlete_id==athlete.id,M.ActivityRecord.activity_type=='training').order_by(M.ActivityRecord.occurred_at)).all()
    result=[]
    for r in records:
        metric=next((m for m in r.metrics if m.metric_type==metric_type),None)
        if metric: result.append({'date':r.occurred_at.isoformat(),'value':metric.value,'unit':metric.unit,'title':r.title})
        elif metric_type=='duration_min' and r.duration_min is not None: result.append({'date':r.occurred_at.isoformat(),'value':r.duration_min,'unit':'мин','title':r.title})
    return result[-60:]

@app.get('/stats/recommendations')
def recommendations(user:M.User=Depends(require_data_consent),db:Session=Depends(get_db)):
    athlete=get_athlete(user)
    records=db.scalars(select(M.ActivityRecord).where(M.ActivityRecord.athlete_id==athlete.id).order_by(M.ActivityRecord.occurred_at.desc()).limit(100)).all()
    if not records: return [{'title':'Начните с первой записи','text':'Добавьте прошедшую тренировку, чтобы сформировать историю прогресса.'}]
    week=[a for a in records if a.occurred_at>=date.today()-timedelta(days=6)]
    tips=[]
    if len(week)<2: tips.append({'title':'Заполняйте дневник регулярно','text':'За последние 7 дней записано мало активностей. Регулярные записи помогут увидеть тенденции.'})
    if not any(a.metrics for a in records if a.activity_type=='training'): tips.append({'title':'Добавляйте числовые показатели','text':'Дистанция, длительность или пульс позволят построить графики изменений.'})
    if not any(a.competition_result for a in records): tips.append({'title':'Фиксируйте результаты стартов','text':'Добавьте уже прошедшее соревнование — сможете отслеживать личные достижения.'})
    if not tips: tips.append({'title':'Продолжайте фиксировать результаты','text':'У вас уже есть данные для анализа. Сравнивайте одинаковые дисциплины и условия тренировок.'})
    return tips

# SportStat v0.5: athlete-initiated coach connections and scoped data access.
from .coach_api import router as coach_connections_router
app.include_router(coach_connections_router)
