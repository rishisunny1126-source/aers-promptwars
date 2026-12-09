from fastapi.testclient import TestClient
from app.main import app

def test_incident_to_mission_to_delivery():
    with TestClient(app) as client:
        report=client.post('/api/incidents',json={
          'description':'Flood emergency: 150 people stranded, 12 injured, urgent drinking water and medical kits needed.',
          'latitude':16.5062,'longitude':80.6480,
          'requested_resources':[{'resource_type':'drinking_water','quantity':300,'unit':'litres'}]
        })
        assert report.status_code==200, report.text
        iid=report.json()['incident_id']
        proposal=client.post(f'/api/incidents/{iid}/reassess')
        assert proposal.status_code==200, proposal.text
        mids=proposal.json()['mission_ids']
        assert mids
        mid=mids[0]
        assert isinstance(client.get('/api/missions').json()[0]['route_geometry'],dict)
        assert client.post(f'/api/missions/{mid}/approve').status_code==200
        for _ in range(5): client.post('/api/simulation/tick')
        detail=client.get(f'/api/missions/{mid}').json()
        assert detail['status']=='ARRIVED'
        delivered={x['resource_type']:x['allocated_quantity'] for x in detail['items']}
        completion=client.post(f'/api/missions/{mid}/complete',json={'confirmed_by':'Test responder','confirmation_reference':'TEST-DELIVERY-1','delivered_items':delivered})
        assert completion.status_code==200, completion.text
        assert completion.json()['status']=='COMPLETED'
        assert client.post(f'/api/missions/{mid}/complete',json={'confirmed_by':'Test responder','confirmation_reference':'TEST-DELIVERY-2','delivered_items':delivered}).status_code==409

def test_road_closure_triggers_route_revision():
    with TestClient(app) as client:
        report=client.post('/api/incidents',json={
          'description':'Flood emergency, 80 people stranded and urgent water needed.',
          'latitude':16.5062,'longitude':80.6480,
          'requested_resources':[{'resource_type':'drinking_water','quantity':250,'unit':'litres'}]
        })
        iid=report.json()['incident_id']
        proposal=client.post(f'/api/incidents/{iid}/reassess').json()
        mid=proposal['mission_ids'][0]
        assert client.post(f'/api/missions/{mid}/approve').status_code==200
        before=client.get(f'/api/missions/{mid}').json()
        edge=before['route_geometry']['edge_ids'][0]
        event=client.post('/api/simulation/event',json={'edge_id':edge})
        assert event.status_code==200,event.text
        after=client.get(f'/api/missions/{mid}').json()
        assert after['route_revision']==2 or after['status']=='BLOCKED'
        assert after['status'] in ('IN_TRANSIT','BLOCKED')

def test_reassessment_is_idempotent_and_inventory_stays_nonnegative():
    with TestClient(app) as client:
        report=client.post('/api/incidents',json={
          'description':'Flood emergency with 50 stranded people; need drinking water.',
          'latitude':16.5062,'longitude':80.6480,
          'requested_resources':[{'resource_type':'drinking_water','quantity':200,'unit':'litres'}]
        })
        iid=report.json()['incident_id']
        first=client.post(f'/api/incidents/{iid}/reassess').json()
        second=client.post(f'/api/incidents/{iid}/reassess').json()
        assert len(first['mission_ids'])>=1
        assert second['mission_ids']==[]
        rows=client.get('/api/resources').json()
        assert all(x['reserved_quantity']<=x['total_quantity'] for x in rows)
        assert all(x['available_quantity']>=0 for x in rows)

def test_invalid_coordinates_rejected():
    with TestClient(app) as client:
        r=client.post('/api/incidents',json={'description':'This is a test emergency report','latitude':120,'longitude':80})
        assert r.status_code==422

def test_out_of_region_incident_requires_review():
    with TestClient(app) as client:
        r=client.post('/api/incidents',json={'description':'Flooding reported with people stranded in the area.','latitude':17.5,'longitude':78.9})
        assert r.status_code==200
        assert r.json()['status']=='NEEDS_REVIEW'
        assert r.json()['location_status']=='OUTSIDE_DEMO_REGION'
        assert client.post(f"/api/incidents/{r.json()['incident_id']}/reassess").status_code==409

def test_partial_delivery_reconciles_returned_cargo_and_keeps_incident_open():
    with TestClient(app) as client:
        report=client.post('/api/incidents',json={
          'description':'Flood report: 40 people stranded and need drinking water.',
          'latitude':16.5062,'longitude':80.6480,
          'requested_resources':[{'resource_type':'drinking_water','quantity':200,'unit':'litres'}]
        })
        iid=report.json()['incident_id']
        mid=client.post(f'/api/incidents/{iid}/reassess').json()['mission_ids'][0]
        client.post(f'/api/missions/{mid}/approve')
        for _ in range(5): client.post('/api/simulation/tick')
        mission=client.get(f'/api/missions/{mid}').json()
        inventory_id=mission['items'][0]['inventory_id']
        before=next(x for x in client.get('/api/resources').json() if x['id']==inventory_id)
        result=client.post(f'/api/missions/{mid}/complete',json={'confirmed_by':'Test responder','confirmation_reference':'PARTIAL-01','delivered_items':{'drinking_water':100}})
        assert result.status_code==200
        assert result.json()['incident_status']=='PARTIALLY_FULFILLED'
        after=next(x for x in client.get('/api/resources').json() if x['id']==inventory_id)
        assert before['total_quantity']-after['total_quantity']==100
        next_proposal=client.post(f'/api/incidents/{iid}/reassess')
        assert next_proposal.status_code==200 and len(next_proposal.json()['mission_ids'])==1

def test_telugu_report_language_uses_telugu_fallback_summary():
    with TestClient(app) as client:
        r = client.post('/api/incidents', json={
            'description':'వరదలు వచ్చాయి. 150 మంది చిక్కుకున్నారు, 12 మంది గాయపడ్డారు. తాగునీరు మరియు వైద్య సహాయం వెంటనే కావాలి.',
            'latitude':16.5062,'longitude':80.6480,'response_language':'te',
            'requested_resources':[{'resource_type':'drinking_water','quantity':100,'unit':'litres'}]
        })
        assert r.status_code == 200, r.text
        body = r.json()
        assert body['analysis']['emergency_type'] == 'flood'
        assert body['analysis']['reported_facts']['affected_people'] == 150
        assert body['analysis']['reported_facts']['injured_people'] == 12
        assert 'అత్యవసర' in body['analysis']['summary']


def test_hindi_report_language_uses_hindi_fallback_summary():
    with TestClient(app) as client:
        r = client.post('/api/incidents', json={
            'description':'बाढ़ आई है। 80 लोग फँसे हैं, 5 लोग घायल हैं। पीने का पानी और चिकित्सा सहायता तुरंत चाहिए।',
            'latitude':16.5062,'longitude':80.6480,'response_language':'hi',
            'requested_resources':[{'resource_type':'drinking_water','quantity':100,'unit':'litres'}]
        })
        assert r.status_code == 200, r.text
        body = r.json()
        assert body['analysis']['emergency_type'] == 'flood'
        assert body['analysis']['reported_facts']['affected_people'] == 80
        assert body['analysis']['reported_facts']['injured_people'] == 5
        assert 'आपातकालीन' in body['analysis']['summary']
