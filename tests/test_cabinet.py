"""Cabinet is same-origin and contains no embedded records or archive references."""
from fastapi.testclient import TestClient
from learnloop.api import create_app


def test_cabinet_assets_and_boundary(tmp_path):
    with TestClient(create_app(db_path=tmp_path/'cabinet.sqlite3')) as client:
        response=client.get('/')
        assert response.status_code==200
        assert 'text/html' in response.headers['content-type']
        assert 'Instructor workspace' in response.text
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
        assert 'director dashboard' in page.text and 'does not enforce access permissions' in page.text
        assert "script-src 'self'" in page.headers['Content-Security-Policy']
        assert page.headers['cache-control'] == 'no-store'
        for path in ('director.mjs', 'director-core.mjs', 'director.css'):
            assert client.get('/static/'+path).status_code == 200
        script = client.get('/static/director.mjs').text
        assert '.innerHTML' not in script and '.reference(' not in script
        assert 'href="/director"' in client.get('/').text  # Navigation from the cabinet.


def test_cabinet_accessibility_and_deadline_hooks(tmp_path):
    """P3 regressions: inline form errors, single scoring action, focusable essay scroller,
    a client deadline, and the layout fix that kept <main> from centring below a long catalog."""
    with TestClient(create_app(db_path=tmp_path/'a11y.sqlite3')) as client:
        page = client.get('/').text
        assert 'id="form-error"' in page and 'id="analyze"' in page and 'id="mode"' not in page
        assert 'class="paper-panel" tabindex="0"' in page
        api = client.get('/static/api.mjs').text
        assert 'AbortController' in api and 'REQUEST_TIMEOUT_MS' in api
        css = client.get('/static/cabinet.css').text
        assert 'main{margin:0 auto;align-self:start}' in css


def test_catalog_assignments_are_valid_input_templates_only():
    import json
    from pathlib import Path
    from learnloop.domain.contracts import GradingInput, text_hash
    from learnloop.catalog_migration import canonical
    catalog=json.loads(Path('web/static/demo-assignment-catalog.json').read_text())
    assert catalog['provenance'].startswith('Authored demonstration')
    for a in catalog['items']:
        value={k:a[k] for k in ('assignment_id','prompt','rubric_version','criteria')}
        value.update(schema_version='1.0.0',request_id='catalog-check',submission_id='catalog-check',text='New essay',text_hash=text_hash('New essay'),rubric_hash=text_hash(canonical({'rubric_version':a['rubric_version'],'criteria':a['criteria']})))
        assert GradingInput.model_validate(value).assignment_id == a['assignment_id']
        assert not {'feedback','rubric_scores','grade_band','student_id'} & a.keys()
