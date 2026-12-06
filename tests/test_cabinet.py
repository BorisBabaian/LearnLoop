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


def test_director_view_served_with_same_boundary(tmp_path):
    with TestClient(create_app(db_path=tmp_path/'director.sqlite3')) as client:
        page = client.get('/director')
        assert page.status_code == 200 and 'text/html' in page.headers['content-type']
        assert 'Director view' in page.text and 'not access control' in page.text
        assert "script-src 'self'" in page.headers['Content-Security-Policy']
        assert page.headers['cache-control'] == 'no-store'
        for path in ('director.mjs', 'director-core.mjs', 'director.css'):
            assert client.get('/static/'+path).status_code == 200
        script = client.get('/static/director.mjs').text
        assert '.innerHTML' not in script and '.reference(' not in script
        assert 'href="/director"' in client.get('/').text  # Navigation from the cabinet.
