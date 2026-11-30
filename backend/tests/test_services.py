import json

import httpx
import pytest
import respx

from app.services import compiler, storage, verifier
from tests.conftest import make_settings


@pytest.mark.parametrize('text,category', [
    ('The streetlight near my house is broken', 'streetlight'),
    ('There is a huge pothole on 5th Cross', 'pothole'),
    ('Garbage dumped outside the school for a week', 'garbage'),
    ('Water pipe burst and leaking near the bus stop', 'water_leak'),
    ('The drain is clogged and overflowing at the junction', 'drainage'),
    ('The park bench is broken', 'other'),
])
def test_categories(text, category):
    assert compiler.compile_rules(text).category == category


def test_duration_words_and_digits():
    assert compiler.parse_duration('not working for five days') == '5 days'
    assert compiler.parse_duration('since 3 weeks') == '3 weeks'
    assert compiler.parse_duration('for a month now') == '1 month'
    assert compiler.parse_duration('it is broken') is None


def test_location_phrases():
    assert compiler.parse_location('streetlight near my house that has not worked') == 'Near my house'
    assert compiler.parse_location('pothole opposite the City Mall, please fix') == 'Opposite the City Mall'
    assert compiler.parse_location('it is dark at night') is None


def test_missing_information():
    c = compiler.compile_rules('Broken streetlight near the temple. Photo attached.')
    assert c.missing_information == [] and c.location.landmark == 'Near the temple'
    assert compiler.compile_rules('Broken streetlight').missing_information == ['location', 'initial_photograph']


def _photo(asset, role):
    return verifier.Photo(role, asset, storage.read(storage.ASSET_PREFIX + asset), asset)


def test_verifier_offline_fixtures(tmp_path):
    s = make_settings(tmp_path)
    dark = verifier.check(s, 'streetlight', 'lit', [_photo('streetlight-before.png', 'before'),
                                                     _photo('streetlight-resolution-dark.png', 'resolution')])
    assert dark.verdict == 'UNVERIFIED' and dark.provider == 'proofloop-offline-fixtures'
    lit = verifier.check(s, 'streetlight', 'lit', [_photo('streetlight-repaired.png', 'resolution')])
    assert lit.verdict == 'VERIFIED'
    unknown = verifier.check(s, 'other', 'x', [verifier.Photo('resolution', 'e1', b'abc')])
    assert unknown.verdict == 'INCONCLUSIVE'


def _completion(content):
    return httpx.Response(200, json={'choices': [{'message': {'content': content}}]})


@respx.mock
def test_verifier_uses_vision_model_when_configured(tmp_path):
    s = make_settings(tmp_path, nrouter_api_key='k', nrouter_base_url='https://llm.test/v1')
    route = respx.post('https://llm.test/v1/chat/completions').mock(return_value=_completion(
        '```json\n{"verdict":"VERIFIED","confidence":0.7,"observations":["lamp lit"],"reasons":["ok"],'
        '"recommended_action":"CLOSE"}\n```'))
    upload = _photo('streetlight-repaired.png', 'after')
    upload.asset = None  # a citizen's own photo, not a bundled demo image
    v = verifier.check(s, 'streetlight', 'lit', [upload])
    assert v.verdict == 'VERIFIED' and v.provider.startswith('nrouter')
    sent = json.loads(route.calls[0].request.content)
    assert any(part.get('type') == 'image_url' for part in sent['messages'][0]['content'])


@respx.mock
def test_verifier_keeps_demo_verdicts_with_a_key(tmp_path):
    s = make_settings(tmp_path, nrouter_api_key='k', nrouter_base_url='https://llm.test/v1')
    route = respx.post('https://llm.test/v1/chat/completions')
    v = verifier.check(s, 'streetlight', 'lit', [_photo('streetlight-resolution-dark.png', 'resolution')])
    assert v.verdict == 'UNVERIFIED' and v.provider == 'proofloop-offline-fixtures' and not route.called


@respx.mock
def test_verifier_falls_back_when_model_fails(tmp_path):
    s = make_settings(tmp_path, nrouter_api_key='k', nrouter_base_url='https://llm.test/v1')
    respx.post('https://llm.test/v1/chat/completions').mock(side_effect=httpx.ConnectTimeout('slow'))
    v = verifier.check(s, 'streetlight', 'lit', [_photo('streetlight-resolution-dark.png', 'resolution')])
    assert v.verdict == 'UNVERIFIED' and v.provider == 'proofloop-offline-fixtures'


@respx.mock
def test_llm_compile_merges_and_validates(tmp_path):
    s = make_settings(tmp_path, nrouter_api_key='k', nrouter_base_url='https://llm.test/v1')
    respx.post('https://llm.test/v1/chat/completions').mock(return_value=_completion(json.dumps({
        'category': 'pothole', 'title': 'Fix pothole on 5th Cross', 'severity': 'high',
        'landmark': 'On 5th Cross', 'duration': '2 weeks', 'photo_mentioned': False,
    })))
    c = compiler.compile_intent(s, 'big hole in the road on 5th cross for two weeks')
    assert c.category == 'pothole' and c.department == 'Roads & Infrastructure'
    assert c.title == 'Fix pothole on 5th Cross' and c.severity == 'high'
    assert c.missing_information == ['initial_photograph'] and c.compiled_by.startswith('nrouter')


def test_evidence_upload_roundtrip(client, png_bytes):
    x = client.post('/api/intents/demo-streetlight/evidence', files={'file': ('a.png', png_bytes, 'image/png')}).json()
    ev = x['evidence'][-1]
    assert ev['sha256'] == storage.sha256(png_bytes) and ev['size'] == len(png_bytes)
    assert ev['meta']['width'] == 40
    assert client.get(ev['url']).content == png_bytes
    assert client.post('/api/intents/demo-streetlight/evidence',
                       files={'file': ('a.txt', b'x', 'text/plain')}).status_code == 415


def test_seed_asset_served(client):
    hero = client.get('/api/intents/demo-streetlight').json()
    r = client.get(hero['evidence'][0]['url'])
    assert r.status_code == 200 and r.headers['content-type'] == 'image/png'


def test_transcribe_requires_key(client):
    r = client.post('/api/voice/transcribe', files={'file': ('a.webm', b'123', 'audio/webm')})
    assert r.status_code == 503
