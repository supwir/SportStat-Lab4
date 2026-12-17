"""Practice #2 regression checks; real PostgreSQL grants are checked separately."""
from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app import models as M
from sqlalchemy import select


def new_user(client):
    docs=client.get('/privacy/documents').json()
    body={'email':f'v04-{uuid4().hex}@example.com','password':'StrongPassword123!',
          'full_name':'Пользователь Тест','role':'athlete',
          'personal_data_consent':True,'health_data_consent':False,
          'consent_version':docs['version']}
    response=client.post('/auth/register',json=body)
    assert response.status_code==201,response.text
    return body,response


def test_legal_documents_and_ip_proof():
    with TestClient(app) as c:
        body,resp=new_user(c)
        docs=c.get('/privacy/documents').json()
        assert 'ПОЛЬЗОВАТЕЛЬСКОЕ СОГЛАШЕНИЕ' in docs['terms']
        assert 'cookies' in docs and 'Cookies' in docs['policy']
        assert 'group' in docs['operator']
        with SessionLocal() as db:
            u=db.scalar(select(M.User).where(M.User.email==body['email']))
            cns=db.scalar(select(M.UserConsent).where(M.UserConsent.user_id==u.id))
            assert cns.ip_address=='testclient'
            assert cns.document_version==docs['version']
            assert cns.document_hash and len(cns.document_hash)==64


def test_http_only_refresh_and_csrf_and_revocation():
    with TestClient(app) as c:
        _,response=new_user(c)
        cookies=response.headers.get_list('set-cookie')
        assert any('sportstat_refresh' in v and 'httponly' in v.lower() for v in cookies)
        assert any('samesite=lax' in v.lower() for v in cookies)
        old_token=response.json()['access_token']
        # Cookie-bearing refresh must require the matching CSRF header.
        assert c.post('/auth/refresh').status_code==403
        csrf=c.cookies.get('sportstat_csrf')
        assert csrf
        assert c.post('/auth/refresh',headers={'X-CSRF-Token':'wrong'}).status_code==403
        refreshed=c.post('/auth/refresh',headers={'X-CSRF-Token':csrf})
        assert refreshed.status_code==200,refreshed.text
        headers={'Authorization':'Bearer '+refreshed.json()['access_token'],'X-CSRF-Token':c.cookies.get('sportstat_csrf')}
        assert c.post('/auth/logout',headers=headers).status_code==204
        assert c.get('/auth/me',headers={'Authorization':'Bearer '+old_token}).status_code==401
        assert c.get('/auth/me',headers={'Authorization':'Bearer '+refreshed.json()['access_token']}).status_code==401
        assert c.post('/auth/refresh').status_code==401


def test_wrong_password_throttle():
    from app.web_security import _attempts
    with TestClient(app) as c:
        email=f'brute-{uuid4().hex}@example.com'
        for _ in range(5):
            assert c.post('/auth/login',json={'email':email,'password':'WrongPassword1'}).status_code==401
        locked=c.post('/auth/login',json={'email':email,'password':'WrongPassword1'})
        assert locked.status_code==429 and 'Retry-After' in locked.headers
        with SessionLocal() as db:
            assert db.scalar(select(M.AuditEvent).where(M.AuditEvent.event_type=='auth.login_failed').limit(1)) is not None
    _attempts.clear()


def test_password_and_server_validation_still_protected():
    with TestClient(app) as c:
        body, response=new_user(c)
        with SessionLocal() as db:
            u=db.scalar(select(M.User).where(M.User.email==body['email']))
            assert u.password_hash.startswith('$2') and body['password'] not in u.password_hash
        token={'Authorization':'Bearer '+response.json()['access_token']}
        assert c.post('/activities',headers=token,json={'activity_type':'training','title':'','sport_type_id':1,'occurred_at':'2026-10-10'}).status_code==422
        assert c.get('/exercises',params={'search':"'; DROP TABLE audit_events;--"}).status_code==200
