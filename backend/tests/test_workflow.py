from fastapi.testclient import TestClient
from app.main import app

client=TestClient(app)
def test_complete_demo():
    x=client.post('/api/demo/reset').json(); i=x['id']
    client.post(f'/api/intents/{i}/approve'); client.post(f'/api/intents/{i}/execute')
    client.post(f'/api/demo/authority-events?intent_id={i}&event_name=false_resolution')
    client.post(f'/api/intents/{i}/verify?confirmed=false'); client.post(f'/api/intents/{i}/follow-up')
    client.post(f'/api/intents/{i}/execute'); client.post(f'/api/demo/authority-events?intent_id={i}&event_name=final_repair')
    assert client.post(f'/api/intents/{i}/verify?confirmed=true').json()['state']=='VERIFIED_COMPLETE'
def test_compiler_missing_location():
    x=client.post('/api/intents/compile',json={'transcript':'Report a broken streetlight'}).json()
    assert 'location' in x['missing_information']
