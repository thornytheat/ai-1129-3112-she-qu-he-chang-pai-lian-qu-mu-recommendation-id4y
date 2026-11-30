from copy import deepcopy

from fastapi.testclient import TestClient

from choirfolio.api import app
from choirfolio.flow import DEFAULT_BOOK
from choirfolio.settings import case_records

client=TestClient(app)


def test_openapi_document_exposes_business_domains():
    routes=client.get('/openapi.json').json()['paths']
    assert {'/api/v1/rehearsal_brief', '/api/v1/score_library', '/api/v1/repertoire_neighbors', '/api/v1/voice_coverage', '/api/v1/rehearsal_load', '/api/v1/conductor_notes'}<=routes.keys()
    assert client.get('/docs').status_code==200


def test_case_and_post_serve_same_receipt():
    sample=client.get('/api/v1/cases/primary/result')
    actual=client.post('/api/v1/search',json=case_records()[0]['request'])
    assert sample.status_code==actual.status_code==200
    assert sample.json()==actual.json()
    assert sample.json()['results']


def test_typed_error_is_http_422():
    payload=case_records()[0]['request'].copy(); payload['criteria']={}
    response=client.post('/api/v1/search',json=payload)
    assert response.status_code==422
    assert response.json()['code']=='REQUEST_INVALID'
    assert set(response.json()['fields'])=={'budget', 'high', 'license', 'low', 'style', 'voices'}


def test_unknown_case_returns_404():
    response=client.get('/api/v1/cases/unknown/result')
    assert response.status_code==404


def test_evaluate_keeps_empty_truth_count():
    response=client.get('/api/v1/evaluate?cutoff=2')
    assert response.status_code==200
    assert response.json()['cases']==3
    assert response.json()['empty_truth']==1


def test_legacy_stage_and_confirmation_flow():
    DEFAULT_BOOK.reset()
    body=deepcopy(case_records()[0]['request'])
    body['text']='河岸旧调'
    collision=client.post('/api/v1/search',json=body).json()
    assert collision['legacy_titles']['mentions'][0]['status']=='旧名撞名'
    assert collision['legacy_titles']['resolved_ids']==[]

    confirm=client.post('/api/v1/legacy_titles/confirm',
                        json={'request':body,'alias':'河岸旧调','provenance':None,'score_id':'H-3'})
    assert confirm.status_code==200
    assert confirm.json()['status']=='已确认'

    repeated=client.post('/api/v1/search',json=body).json()
    assert repeated['legacy_titles']['mentions'][0]['status']=='确认沿用'
    assert repeated['legacy_titles']['resolved_ids']==['H-3']
    assert repeated['audit']['selection_order'][0]=='H-3'

    other=deepcopy(body); other['text']='河岸旧调 民谣'
    reopened=client.post('/api/v1/search',json=other).json()
    assert reopened['legacy_titles']['sheet_id']!=repeated['legacy_titles']['sheet_id']
    assert reopened['legacy_titles']['mentions'][0]['status']=='旧名撞名'
    DEFAULT_BOOK.reset()


def test_legacy_confirm_rejects_unknown_candidate():
    DEFAULT_BOOK.reset()
    body=deepcopy(case_records()[0]['request'])
    body['text']='河岸旧调'
    response=client.post('/api/v1/legacy_titles/confirm',
                         json={'request':body,'alias':'河岸旧调','provenance':None,'score_id':'H-99'})
    assert response.status_code==422
    assert '候选集合' in response.json()['detail']
    DEFAULT_BOOK.reset()


def test_legacy_confirm_requires_fields():
    response=client.post('/api/v1/legacy_titles/confirm',json={'alias':'河岸旧调'})
    assert response.status_code==422
    assert 'request' in response.json()['detail']
