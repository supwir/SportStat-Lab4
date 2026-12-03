"""Additional tests for lab 4: auth, access and account lifecycle."""
from tests.test_api import _register
from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app import models as M
from sqlalchemy import select


def test_refresh_and_access_token_type():
    with TestClient(app) as client:
        owner=_register(client)
        # Helpers returned by the existing register endpoint are access headers.
        assert client.get('/auth/me',headers=owner).status_code==200
        login=client.post('/auth/login',json={'email':client.get('/auth/me',headers=owner).json()['email'],'password':'Password123!'})
        assert login.status_code==200,login.text
        tokens=login.json()
        assert tokens['refresh_token']
        assert client.get('/auth/me',headers={'Authorization':'Bearer '+tokens['refresh_token']}).status_code==401
        refreshed=client.post('/auth/refresh',json={'refresh_token':tokens['refresh_token']})
        assert refreshed.status_code==200,refreshed.text
        assert client.get('/auth/me',headers={'Authorization':'Bearer '+refreshed.json()['access_token']}).status_code==200
        assert client.post('/auth/refresh',json={'refresh_token':tokens['access_token']}).status_code==401


def test_role_restrictions_and_security_audit():
    with TestClient(app) as client:
        owner=_register(client)
        assert client.get('/admin/users',headers=owner).status_code==403
        assert client.get('/admin/audit',headers=owner).status_code==403
        with SessionLocal() as db:
            me=db.scalar(select(M.User).where(M.User.email==client.get('/auth/me',headers=owner).json()['email']))
            me.role='admin'
            db.commit()
        assert client.get('/admin/users',headers=owner).status_code==200
        events=client.get('/admin/audit',headers=owner)
        assert events.status_code==200
        assert any(e['event_type']=='auth.register' for e in events.json())


def test_account_deletion_invalidates_token():
    with TestClient(app) as client:
        owner=_register(client)
        assert client.request('DELETE','/auth/account',headers=owner,json={'password':'wrong'}).status_code==403
        assert client.request('DELETE','/auth/account',headers=owner,json={'password':'Password123!'}).status_code==204
        assert client.get('/auth/me',headers=owner).status_code==401


def test_backend_validation_and_file_limits():
    with TestClient(app) as client:
        owner=_register(client)
        sports=client.get('/sports').json()
        bad=client.post('/activities',headers=owner,json={'activity_type':'competition','title':'Без результата','sport_type_id':sports[0]['id'],'occurred_at':'2026-11-10'})
        assert bad.status_code==422
        assert bad.json()['error']=='Ошибка валидации запроса'
        act=client.post('/activities',headers=owner,json={'activity_type':'training','title':'Бег','sport_type_id':sports[0]['id'],'occurred_at':'2026-11-10'})
        rid=act.json()['id']
        huge=client.post('/imports/csv',headers=owner,data={'activity_id':rid},files={'file':('oversize.csv',b'x'*(1024*1024+100),'text/csv')})
        assert huge.status_code==413
        # SQL injection-like text is never interpolated into SQL; ORM uses bound params.
        assert client.get('/exercises',params={'search':"'; DROP TABLE users; --"}).status_code==200
        assert client.get('/auth/me',headers=owner).status_code==200
