import json
from app import config
from app.db import init_db, connect
from app.engine import seed, understand, priority, route_between, log

def test_deterministic_extraction_and_priority():
    a=understand('Flood: 150 people stranded, 12 injured, urgently need drinking water and medical assistance')
    assert a['reported_facts']['affected_people']==150
    assert a['reported_facts']['injured_people']==12
    assert a['reported_facts']['people_trapped'] is True
    assert any(x['resource_type']=='drinking_water' for x in a['requested_resources'])
    assert priority(a)[0]=='P1'

def test_route_uses_graph_and_reports_geometry():
    r=route_between((16.515,80.635),(16.5062,80.6480))
    assert r and r['source']=='synthetic_networkx_graph'
    assert r['distance_km']>0 and len(r['coordinates'])>=2

def test_seed_is_synthetic_and_idempotent():
    seed()
    with connect() as c:
        assert c.execute('select count(*) from facilities').fetchone()[0]==12
        assert c.execute('select count(*) from vehicles').fetchone()[0]==12
        assert c.execute("select count(*) from facilities where verification_status='UNVERIFIED'").fetchone()[0]==12

def test_telugu_emergency_extraction():
    from app.engine import understand
    result = understand('వరదలు వచ్చాయి. 150 మంది చిక్కుకున్నారు, 12 మంది గాయపడ్డారు. తాగునీరు మరియు వైద్య సహాయం వెంటనే కావాలి.')
    assert result['emergency_type'] == 'flood'
    assert result['reported_facts']['affected_people'] == 150
    assert result['reported_facts']['injured_people'] == 12
    assert result['reported_facts']['people_trapped'] is True
    assert {x['resource_type'] for x in result['requested_resources']} >= {'drinking_water','medical_kit'}

def test_hindi_emergency_extraction():
    from app.engine import understand
    result = understand('बाढ़ आई है। 80 लोग फँसे हैं, 5 लोग घायल हैं। पीने का पानी और चिकित्सा सहायता तुरंत चाहिए।')
    assert result['emergency_type'] == 'flood'
    assert result['reported_facts']['affected_people'] == 80
    assert result['reported_facts']['injured_people'] == 5
    assert result['reported_facts']['people_trapped'] is True
    assert {x['resource_type'] for x in result['requested_resources']} >= {'drinking_water','medical_kit'}
