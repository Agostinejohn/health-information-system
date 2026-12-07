from tests import app, client


def test_health_endpoint(client):
    response = client.get('/')
    assert response.status_code == 200
    assert response.get_json()['status'] == 'ok'


def test_liveness_endpoint(client):
    response = client.get('/health/live')
    assert response.status_code == 200
    assert response.get_json() == {'status': 'alive'}


def test_readiness_endpoint(client):
    response = client.get('/health/ready')
    assert response.status_code == 200
    assert response.get_json() == {'status': 'ready'}


def test_openapi_document_endpoint(client):
    response = client.get('/openapi.json')
    assert response.status_code == 200
    document = response.get_json()
    assert document['openapi'] == '3.0.3'
    assert document['info']['title'] == 'Health Information System API'


def test_swagger_ui_endpoint(client):
    response = client.get('/docs')
    assert response.status_code == 200
    assert b'SwaggerUIBundle' in response.data
