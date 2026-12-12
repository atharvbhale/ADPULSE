from app.core.database import get_db
from app.main import app
from app.models.analysis import CreativeAnalysis
from app.models.workspace import Workspace


def _db_session():
    generator = app.dependency_overrides[get_db]()
    return generator, next(generator)


def test_persisted_workflow_from_fact_to_learning(client):
    workspace_response = client.get('/api/v1/workspaces')
    assert workspace_response.status_code == 200, workspace_response.text
    workspace_id = workspace_response.json()[0]['id']

    ad_response = client.post('/api/v1/ads', json={
        'source': 'manual', 'source_ad_id': 'workflow-test-ad',
        'page_name': 'Workflow Sample Brand', 'ad_text': 'Practice English every day.',
        'collection_run_id': 'workflow-test-run', 'raw_record': {},
    })
    assert ad_response.status_code == 201, ad_response.text
    ad_id = ad_response.json()['ad']['id']

    generator, db = _db_session()
    try:
        analysis = CreativeAnalysis(
            ad_id=ad_id, provider='test', model_name='fixture-model',
            analysis_version='test', input_sha256='a' * 64,
            status='completed', analysis_basis='copy_only', score=None,
            result={
                'summary': 'A test summary',
                'evidence': [{
                    'claim': 'The ad says practice English every day.',
                    'quote': 'Practice English every day.',
                    'source': 'ad_copy', 'verification': 'matched',
                    'start_seconds': None, 'end_seconds': None,
                    'confidence': 'medium', 'limitations': ['Copy match is not external truth verification'],
                }],
            },
        )
        db.add(analysis)
        db.commit()
        db.refresh(analysis)
        analysis_id = analysis.id
    finally:
        try:
            next(generator)
        except StopIteration:
            pass

    fact = client.post('/api/v1/workflow/product-facts', json={
        'workspace_id': workspace_id, 'brand_name': 'Workflow Sample Brand', 'title': 'Daily practice',
        'statement': 'The product supports daily English speaking practice.',
        'fact_type': 'capability', 'source_reference': 'Product documentation, section 2',
    })
    assert fact.status_code == 201, fact.text
    assert client.get(f'/api/v1/workflow/product-facts?workspace_id={workspace_id}').json()[0]['id'] == fact.json()['id']

    opportunity_payload = {
        'analysis_id': analysis_id, 'evidence_index': 0,
        'title': 'Clarify learner proof',
        'rationale': 'Test a clearer proof point using the reviewed source context.',
    }
    blocked_opportunity = client.post('/api/v1/workflow/opportunities', json=opportunity_payload)
    assert blocked_opportunity.status_code == 409

    review = client.post('/api/v1/workflow/reviews', json={
        'analysis_id': analysis_id, 'evidence_index': 0, 'decision': 'accepted',
        'note': 'Quote matches the captured ad copy; truth not independently verified.',
    })
    assert review.status_code == 201, review.text
    assert review.json()['evidence_snapshot']['quote'] == 'Practice English every day.'

    invalid_review = client.post('/api/v1/workflow/reviews', json={
        'analysis_id': analysis_id, 'evidence_index': 9, 'decision': 'accepted',
    })
    assert invalid_review.status_code == 422

    opportunity = client.post('/api/v1/workflow/opportunities', json=opportunity_payload)
    assert opportunity.status_code == 201, opportunity.text

    experiment = client.post('/api/v1/workflow/experiments', json={
        'workspace_id': workspace_id, 'ad_id': ad_id, 'analysis_id': analysis_id,
        'opportunity_id': opportunity.json()['id'],
        'title': 'Proof-led opening test',
        'category': 'trust_proof',
        'hypothesis': 'A proof-led opening may improve qualified engagement; this requires a controlled test.',
        'change_description': 'Move the documented learner proof into the opening scene.',
        'primary_metric': 'qualified_click_through_rate',
        'guardrail_metric': 'landing_page_conversion_rate',
    })
    assert experiment.status_code == 201, experiment.text
    experiment_id = experiment.json()['id']

    control = client.post(f'/api/v1/workflow/experiments/{experiment_id}/variants', json={
        'name': 'Control', 'description': 'Existing creative', 'is_control': True,
    })
    challenger = client.post(f'/api/v1/workflow/experiments/{experiment_id}/variants', json={
        'name': 'Proof-led', 'description': 'Creative with proof-led opening',
    })
    assert control.status_code == 201, control.text
    assert challenger.status_code == 201, challenger.text

    result = client.post(f'/api/v1/workflow/experiments/{experiment_id}/results', json={
        'variant_id': challenger.json()['id'], 'metric_name': 'qualified_click_through_rate',
        'metric_value': 0.027, 'unit': 'ratio', 'sample_size': 1200,
        'source': 'manual', 'note': 'Illustrative fixture is not used here; manually entered test observation.',
    })
    assert result.status_code == 201, result.text
    assert result.json()['illustrative'] is False

    learning = client.post('/api/v1/workflow/learnings', json={
        'workspace_id': workspace_id, 'experiment_id': experiment_id,
        'statement': 'The proof-led variant was tested; interpret the observed result only with the recorded sample and period.',
        'scope': 'workspace', 'confidence': 'low',
        'source_reference': 'Internal experiment record',
    })
    assert learning.status_code == 201, learning.text

    saved_experiments = client.get(f'/api/v1/workflow/experiments?workspace_id={workspace_id}')
    assert saved_experiments.status_code == 200
    assert saved_experiments.json()[0]['variants']
    assert saved_experiments.json()[0]['results']
    assert client.get(f'/api/v1/workflow/learnings?workspace_id={workspace_id}').json()[0]['id'] == learning.json()['id']


def test_workflow_rejects_workspace_from_another_organisation(client):
    response = client.get('/api/v1/workflow/product-facts?workspace_id=987654')
    assert response.status_code == 404


def test_ads_manager_csv_import_records_observations_without_winner_claim(client):
    workspace_id = client.get('/api/v1/workspaces').json()[0]['id']
    created = client.post('/api/v1/workflow/experiments', json={
        'workspace_id': workspace_id,
        'title': 'CSV import verification',
        'hypothesis': 'A clearer opening may improve qualified engagement; test this with campaign data.',
        'change_description': 'Move product proof into the first scene.',
        'primary_metric': 'qualified_click_through_rate',
        'guardrail_metric': 'landing_page_conversion_rate',
    })
    assert created.status_code == 201, created.text
    experiment_id = created.json()['id']

    control = client.post(f'/api/v1/workflow/experiments/{experiment_id}/variants', json={
        'name': 'Control', 'description': 'Current creative', 'is_control': True,
    })
    assert control.status_code == 201

    csv_bytes = (
        'metric_name,metric_value,unit,variant_name,sample_size,period_start,period_end\n'
        'qualified_click_through_rate,0.021,ratio,Control,1200,2026-11-01,2026-11-07\n'
    ).encode()
    imported = client.post(
        f'/api/v1/workflow/experiments/{experiment_id}/results/import',
        files={'file': ('ads-manager-export.csv', csv_bytes, 'text/csv')},
    )
    assert imported.status_code == 201, imported.text
    body = imported.json()
    assert body['imported'] == 1
    assert body['results'][0]['source'] == 'ads_manager_csv'
    assert body['results'][0]['variant_id'] == control.json()['id']
    assert body['results'][0]['illustrative'] is False
    assert 'does not declare a winning variant' in body['notice']

    invalid_csv = (
        'metric_name,metric_value,unit,sample_size\n'
        'qualified_click_through_rate,0.02,ratio,-1\n'
    ).encode()
    rejected = client.post(
        f'/api/v1/workflow/experiments/{experiment_id}/results/import',
        files={'file': ('invalid.csv', invalid_csv, 'text/csv')},
    )
    assert rejected.status_code == 422
    rows = client.get(f'/api/v1/workflow/experiments/{experiment_id}/results')
    assert rows.status_code == 200
    assert len(rows.json()) == 1


def test_product_facts_are_scoped_to_a_workspace_brand(client):
    workspace_id = client.get('/api/v1/workspaces').json()[0]['id']
    for brand, statement in [
        ('Lingo Loop', 'Supports guided English speaking practice.'),
        ('Parlo', 'Provides pronunciation exercises for learners.'),
    ]:
        created = client.post('/api/v1/workflow/product-facts', json={
            'workspace_id': workspace_id, 'brand_name': brand,
            'title': f'{brand} capability', 'statement': statement,
            'fact_type': 'capability', 'source_reference': f'{brand} product documentation',
        })
        assert created.status_code == 201, created.text

    lingo = client.get(f'/api/v1/workflow/product-facts?workspace_id={workspace_id}&brand_name=Lingo%20Loop')
    parlo = client.get(f'/api/v1/workflow/product-facts?workspace_id={workspace_id}&brand_name=Parlo')
    assert len(lingo.json()) == 1
    assert lingo.json()[0]['brand_name'] == 'Lingo Loop'
    assert len(parlo.json()) == 1
    assert parlo.json()[0]['brand_name'] == 'Parlo'
