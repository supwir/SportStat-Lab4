"""Consent and permission checks (isolated test db set by test_api.py)."""
from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app import models as M
from sqlalchemy import select


def register_body(**updates):
    data={'email':f'privacy-{uuid4().hex}@example.com', 'password':'Password123!',
          'full_name':'Тестовый Пользователь', 'role':'athlete',
          'personal_data_consent':True,'health_data_consent':False,
          'consent_version':'2026-12-17.2'}
    data.update(updates)
    return data


def test_registration_requires_fresh_and_explicit_consent():
    with TestClient(app) as c:
        assert c.post('/auth/register',json=register_body(personal_data_consent=False)).status_code==422
        assert c.post('/auth/register',json=register_body(consent_version='old')).status_code==409
        data=register_body()
        res=c.post('/auth/register',json=data)
        assert res.status_code==201,res.text
        with SessionLocal() as db:
            u=db.scalar(select(M.User).where(M.User.email==data['email']))
            record=db.scalar(select(M.UserConsent).where(M.UserConsent.user_id==u.id))
            assert record.consent_type=='personal_data'
            assert record.document_hash and len(record.document_hash)==64
            assert u.password_hash!=data['password'] and u.password_hash.startswith('$2')


def test_health_data_requires_distinct_permission():
    with TestClient(app) as c:
        res=c.post('/auth/register',json=register_body())
        token={'Authorization':'Bearer '+res.json()['access_token']}
        assert c.post('/measurements',headers=token,json={'metric_type':'weight_kg','value':70}).status_code==403
        docs=c.get('/privacy/documents').json()
        grant=c.post('/privacy/accept',headers=token,json={'consent_type':'health_data','consent_version':docs['version'],'accepted':True})
        assert grant.status_code==200,grant.text
        assert grant.json()['health_data'] is True
        assert c.post('/measurements',headers=token,json={'metric_type':'weight_kg','value':70}).status_code==201


def test_coach_has_no_access_to_athlete_diary_or_administration():
    with TestClient(app) as c:
        coach=c.post('/auth/register',json=register_body(role='coach'))
        assert coach.status_code==201,coach.text
        token={'Authorization':'Bearer '+coach.json()['access_token']}
        assert c.get('/coach/overview',headers=token).status_code==200
        assert c.get('/activities',headers=token).status_code==403
        assert c.get('/profile',headers=token).status_code==403
        assert c.get('/admin/users',headers=token).status_code==403
        assert c.get('/auth/me',headers=token).json()['role']=='coach'


def test_legacy_account_must_confirm_consent_before_diary_access():
    with TestClient(app) as c:
        from app.security import hash_password
        with SessionLocal() as db:
            u=M.User(email=f'legacy-{uuid4().hex}@example.com',display_name='Старый аккаунт',
                     password_hash=hash_password('Password123!'),role='coach')
            db.add(u)
            db.commit()
            email=u.email
        login=c.post('/auth/login',json={'email':email,'password':'Password123!'})
        h={'Authorization':'Bearer '+login.json()['access_token']}
        assert c.get('/coach/overview',headers=h).status_code==403
        docs=c.get('/privacy/documents').json()
        ok=c.post('/privacy/accept',headers=h,json={'consent_type':'personal_data','consent_version':docs['version'],'accepted':True})
        assert ok.status_code==200
        assert c.get('/coach/overview',headers=h).status_code==200


def test_session_response_not_cached():
    with TestClient(app) as c:
        response=c.get('/privacy/documents')
        assert response.headers['cache-control']=='no-store'
        assert response.headers['x-content-type-options']=='nosniff'


def test_withdraw_health_deletes_measurements_and_blocks_future_writes():
    with TestClient(app) as c:
        body=register_body(health_data_consent=True)
        reg=c.post('/auth/register',json=body)
        assert reg.status_code==201
        h={'Authorization':'Bearer '+reg.json()['access_token']}
        assert c.post('/measurements',headers=h,json={'metric_type':'weight_kg','value':72.5}).status_code==201
        assert c.get('/profile',headers=h).json()['measurements']
        assert c.post('/privacy/withdraw-health',headers=h).status_code==200
        assert c.get('/privacy/status',headers=h).json()['health_data'] is False
        assert c.get('/profile',headers=h).json()['measurements']==[]
        assert c.post('/measurements',headers=h,json={'metric_type':'weight_kg','value':73.2}).status_code==403
        assert c.get('/privacy/history',headers=h).status_code==200
