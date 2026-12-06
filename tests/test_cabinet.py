"""Cabinet is same-origin and contains no embedded records or archive references."""
from fastapi.testclient import TestClient
from learnloop.api import create_app


def test_cabinet_assets_and_boundary(tmp_path):
    with TestClient(create_app(db_path=tmp_path/'cabinet.sqlite3')) as client:
        response=client.get('/')
        assert response.status_code==200
        assert 'text/html' in response.headers['content-type']
        assert 'Кабинет преподавателя' in response.text
        assert 'Content-Security-Policy' in response.headers
        assert response.headers['cache-control']=='no-store'
        for path in ('cabinet.mjs','cabinet-core.mjs','cabinet.css','api.mjs','synthetic-example.json'):
            assert client.get('/static/'+path).status_code==200
        script=client.get('/static/cabinet.mjs').text
        assert '.innerHTML' not in script and '.reference(' not in script
        assert client.get('/data/local/reviews.sqlite3').status_code==404
        assert client.get('/').text.find('rubric_scores')==-1
        assert client.get('/static/synthetic-example.json').json()['submission_id'].startswith('synthetic-')
