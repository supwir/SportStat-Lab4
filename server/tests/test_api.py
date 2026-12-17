"""Run with DATABASE_URL=sqlite:///./test_sportstat.db SEED_DEMO=false pytest -q."""
import os
os.environ['DATABASE_URL']='sqlite:///./test_sportstat.db'
os.environ['SEED_DEMO']='false'
os.environ['TESTING']='true'
os.environ['JWT_SECRET']='test_only_secret_for_isolated_local_api_unit_tests_123456'
from fastapi.testclient import TestClient
from app.main import app


def test_registration_and_activity_round_trip():
    with TestClient(app) as client:
        import uuid
        email=f'test-{uuid.uuid4().hex}@example.org'
        reg=client.post('/auth/register',json={'email':email,'password':'Password123!','full_name':'Тестовый Спортсмен','role':'athlete','personal_data_consent':True,'health_data_consent':True,'consent_version':'2026-12-17.3'})
        assert reg.status_code==201,reg.text
        headers={'Authorization':'Bearer '+reg.json()['access_token']}
        sports=client.get('/sports').json()
        assert len(sports)>0
        create=client.post('/activities',headers=headers,json={'activity_type':'training','title':'Бег вечером','sport_type_id':sports[0]['id'],'occurred_at':'2026-11-01','exercises':[],'metrics':[{'metric_type':'distance_km','value':5.2}]})
        assert create.status_code==201,create.text
        rid=create.json()['id']
        assert client.get('/activities/'+rid,headers=headers).json()['metrics'][0]['value']==5.2
        assert client.get('/stats/overview',headers=headers).status_code==200
        assert client.delete('/activities/'+rid,headers=headers).status_code==204
        assert client.get('/activities/'+rid,headers=headers).status_code==404


def test_unauthorized_and_data_validation():
    with TestClient(app) as client:
        assert client.get('/activities').status_code==401
        assert client.post('/auth/login',json={'email':'missing@test.org','password':'wrong'}).status_code==401


def _register(client, name='Тестовый атлет'):
    import uuid
    email=f'{uuid.uuid4().hex}@example.org'
    resp=client.post('/auth/register',json={'email':email,'password':'Password123!','full_name':name,'role':'athlete','personal_data_consent':True,'health_data_consent':True,'consent_version':'2026-12-17.3'})
    assert resp.status_code==201,resp.text
    return {'Authorization':'Bearer '+resp.json()['access_token']}


def test_competition_update_and_user_isolation():
    with TestClient(app) as client:
        owner=_register(client)
        other=_register(client,'Чужой пользователь')
        sport_id=client.get('/sports').json()[0]['id']
        payload={'activity_type':'competition','title':'Первый старт','sport_type_id':sport_id,'occurred_at':'2026-11-10',
                 'competition_result':{'discipline':'Бег 5 км','result_value':1420,'unit':'сек','place':9}}
        created=client.post('/activities',headers=owner,json=payload)
        assert created.status_code==201,created.text
        cid=created.json()['id']
        assert client.get('/activities/'+cid,headers=other).status_code==404
        assert client.put('/activities/'+cid,headers=other,json=payload).status_code==404
        assert client.delete('/activities/'+cid,headers=other).status_code==404
        payload['competition_result']['place']=7
        updated=client.put('/activities/'+cid,headers=owner,json=payload)
        assert updated.status_code==200,updated.text
        assert updated.json()['competition_result']['place']==7
        payload['competition_result']['place']=5
        updated=client.put('/activities/'+cid,headers=owner,json=payload)
        assert updated.status_code==200,updated.text
        assert updated.json()['competition_result']['place']==5


def test_training_csv_import_and_deduplication():
    with TestClient(app) as client:
        owner=_register(client)
        sport_id=client.get('/sports').json()[0]['id']
        payload={'activity_type':'training','title':'Пробежка','sport_type_id':sport_id,'occurred_at':'2026-11-01','metrics':[]}
        rec=client.post('/activities',headers=owner,json=payload)
        assert rec.status_code==201,rec.text
        cid=rec.json()['id']
        upload={'activity_id':cid}
        file=('result.csv',b'metric_type,value\ndistance_km,3.4\navg_hr_bpm,132\n','text/csv')
        res=client.post('/imports/csv',headers=owner,data=upload,files={'file':file})
        assert res.status_code==200,res.text
        assert res.json()['rows']==2
        dupe=client.post('/imports/csv',headers=owner,data=upload,files={'file':file})
        assert dupe.status_code==409,dupe.text
        detail=client.get('/activities/'+cid,headers=owner).json()
        assert len(detail['metrics'])==2
        assert detail['metrics'][0]['source']=='csv'


def test_csv_competition_and_profile_measurement():
    with TestClient(app) as client:
        owner=_register(client)
        sports=client.get('/sports').json()
        p=client.put('/profile',headers=owner,json={'full_name':'Новый Атлет','sport_type_id':sports[0]['id'],'about':'Люблю бег'})
        assert p.status_code==200,p.text
        m=client.post('/measurements',headers=owner,json={'metric_type':'weight_kg','value':78.1})
        assert m.status_code==201,m.text
        assert client.get('/profile',headers=owner).json()['measurements'][0]['value']==78.1
        record={'activity_type':'competition','title':'Весенний старт','sport_type_id':sports[0]['id'],'occurred_at':'2026-11-02',
                'competition_result':{'discipline':'5 км','result_value':1600,'unit':'сек','place':19}}
        r=client.post('/activities',headers=owner,json=record)
        assert r.status_code==201,r.text
        upload=client.post('/imports/csv',headers=owner,data={'activity_id':r.json()['id']},files={'file':('comp.csv','discipline,result_value,unit,place\nБег 5 км,1459,сек,12\n'.encode('utf-8'),'text/csv')})
        assert upload.status_code==200,upload.text
        result=client.get('/activities/'+r.json()['id'],headers=owner).json()['competition_result']
        assert result['place']==12 and result['result_value']==1459
