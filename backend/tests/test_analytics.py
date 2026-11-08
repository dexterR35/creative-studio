from datetime import datetime, timezone
import pytest
from app.analytics import build_report

CURRENT = datetime(2026, 11, 3, 12, tzinfo=timezone.utc)


def job(index=1, **values):
    base = dict(id=str(index).zfill(32), type='generation', status='completed', created_at='2026-11-03T10:00:00+00:00',
                started_at='2026-11-03T10:00:02+00:00', completed_at='2026-11-03T10:00:12+00:00',
                payload={'model': 'qwen21', 'steps': 8, 'guidance': 1, 'seed': 7, 'width': 768, 'height': 512}, metrics={'processing_seconds': 10})
    return {**base, **values}


def test_full_history_statistics_and_parameter_reuse():
    rows = [job(), job(2, metrics={'processing_seconds': 20}), job(3, metrics={'processing_seconds': 30},
                payload={**job()['payload'], 'seed': 8, 'reference_ids': ['a'*32], 'mask_id': 'b'*32}),
            job(4, status='failed', error='CUDA out of memory'), job(5, status='cancelled'), job(6, status='queued')]
    report = build_report(rows, current=CURRENT)
    summary = report['summary']
    assert (summary['completed'], summary['failed'], summary['cancelled'], summary['active']) == (3, 1, 1, 1)
    assert (summary['average_seconds'], summary['median_seconds'], summary['p95_seconds']) == (20, 20, 30)
    assert summary['success_rate'] == 75 and summary['average_wait'] == 2
    assert summary['masked_jobs'] == summary['reference_jobs'] == 1
    assert report['seeds']['recorded'] == 3 and report['seeds']['unique'] == 2 and report['seeds']['repeated'] == 1
    assert report['configurations'][0]['steps'] == 8 and not report['configurations'][0]['guidance_used']
    assert report['failures'] == [{'reason': 'Out of memory', 'count': 1}]


def test_all_history_is_not_limited_to_500_jobs():
    report = build_report([job(index) for index in range(650)], period='all', current=CURRENT)
    assert report['summary']['completed'] == 650
    assert len(report['recent']) == 20 and len(report['daily']) == 30
    assert report['pagination']['recent']['total'] == 650


def test_missing_timings_do_not_become_zero_and_seed_identity_includes_model():
    missing = {'metrics': {}, 'started_at': None, 'completed_at': None}
    report = build_report([job(**missing), job(2, **missing, payload={**job()['payload'], 'model': 'flux3-klein-base', 'guidance': 3.5})], current=CURRENT)
    assert report['summary']['average_seconds'] is None and report['summary']['timed_jobs'] == 0
    assert report['seeds']['unique'] == 2 and report['seeds']['repeated'] == 0
    assert any(item['guidance'] == 3.5 and item['guidance_used'] for item in report['configurations'])
    assert all(item['seconds'] is None for item in report['recent'])


def test_bucharest_midnight_boundaries_and_model_filter():
    rows = [job(1, created_at='2026-10-27T21:59:59Z'), job(2, created_at='2026-10-27T22:00:00Z'),
            job(3, payload={**job()['payload'], 'model': 'flux3-klein-base'}), job(4, created_at='invalid'),
            job(5, trashed_at='now'), job(6, created_at='2026-11-04T12:00:00Z')]
    report = build_report(rows, period='7', model='qwen21', current=CURRENT)
    assert report['summary']['jobs'] == 1
    assert report['daily'][0]['date'] == '2026-10-28' and report['daily'][0]['completed'] == 1
    assert len(report['available_models']) == 2


def test_summer_timezone_and_excluded_diagnostics():
    current = datetime(2026, 7, 10, 12, tzinfo=timezone.utc)
    rows = [job(1, created_at='2026-07-03T20:59:59Z'), job(2, created_at='2026-07-03T21:00:00Z'),
            job(3, created_at='2026-07-10T10:00:00Z', payload={'model': 'diagnostic'}), job(4, type='unload')]
    report = build_report(rows, current=current)
    assert report['summary']['completed'] == 1
    assert report['daily'][0]['date'] == '2026-07-04'


def test_download_traffic_is_separate_from_legacy_completed_file_sizes():
    rows = [job(1, type='install', payload={'model_id': 'qwen21'}, result={'downloaded_bytes': 1000, 'network_bytes': 200, 'reused_components': 2}),
            job(2, type='install', status='cancelled', payload={'model_id': 'qwen21'}, result=None, metrics={'network_bytes': 50}),
            job(3, type='install', payload={'model_id': 'qwen21'}, result={'downloaded_bytes': 900})]
    report = build_report(rows, current=CURRENT)
    assert report['summary']['jobs'] == 0
    assert report['downloads']['network_bytes'] == 250
    assert report['downloads']['measured_attempts'] == 2 and report['downloads']['legacy_attempts'] == 1
    assert report['downloads']['reused_components'] == 2


def test_remote_report_excludes_downloads_hardware_and_private_strings():
    rows = [job(metrics={'processing_seconds': 12, 'peak_vram_mb': 7000}, error=r'D:\ComfyUI\private\secret'),
            job(2, type='install', payload={'model_id': 'private-download'})]
    report = build_report(rows, current=CURRENT, local=False)
    assert 'downloads' not in report and 'peak_vram_mb' not in str(report)
    assert 'private-download' not in str(report) and 'ComfyUI' not in str(report)
    assert 'prompt' not in report['recent'][0]['settings']


def test_prompt_expansions_count_as_separate_persisted_events():
    event = job(2, type='prompt', payload={'model': 'flux3-prompt-upsampler'}, metrics={'processing_seconds': 60})
    report = build_report([job()], [event], current=CURRENT)
    assert report['summary']['generation'] == report['summary']['prompt'] == 1
    assert len(report['configurations']) == 1


def test_restart_recovers_prompt_events_without_counting_downtime(monkeypatch):
    from types import SimpleNamespace
    from app.runtime import Runtime
    records = [job(1, type='prompt', status='running', metrics={}), job(2, type='prompt')]
    def update(kind, id, **values):
        next(item for item in records if item['id'] == id).update(values)
    store = SimpleNamespace(all=lambda kind: records if kind == 'analytics_events' else [], update=update)
    runtime = Runtime(store)
    monkeypatch.setattr(runtime, 'run', lambda: None)
    runtime.start(); runtime.close()
    assert records[0]['status'] == 'failed' and records[1]['status'] == 'completed'
    report = build_report([], records, current=CURRENT)
    assert report['summary']['active'] == 0
    assert next(item for item in report['recent'] if item['id'] == records[0]['id'])['seconds'] is None


def test_analytics_endpoint_filters_and_tunnel_permissions(client, monkeypatch):
    from app import main, remote
    rows = [job(), job(2, type='install', payload={'model_id': 'qwen21'}, result={'network_bytes': 123})]
    monkeypatch.setattr(main.store, 'all', lambda kind: rows if kind == 'jobs' else [])
    assert client.get('/api/v1/analytics?period=all&model=qwen21').json()['downloads']['network_bytes'] == 123
    assert client.get('/api/v1/analytics?period=invalid').status_code == 422
    monkeypatch.setenv('AICS_TUNNEL_PASSWORD', 'analytics-test-password')
    headers = {'host': 'example.trycloudflare.com', 'cf-ray': 'test', 'cookie': f'{remote.COOKIE}={remote.session_token()}'}
    response = client.get('/api/v1/analytics?period=all', headers=headers)
    assert response.status_code == 200 and 'downloads' not in response.json()


@pytest.mark.parametrize('failed', [False, True])
def test_prompt_tracking_persists_outcomes_without_prompt_text(client, monkeypatch, failed):
    from app import main
    source = 'A private idea that must not be copied into analytics'
    def expand(*args):
        if failed: raise ValueError('Test inference failure')
        return {'prompt': 'A detailed description of a sunlit room with large windows.', 'provider': 'flux3'}
    monkeypatch.setattr(main.prompts, 'expand', expand)
    monkeypatch.setattr(main.runtime, 'unload', lambda: None)
    response = client.post('/api/v1/prompts/expand', json={'prompt': source})
    assert response.status_code == (422 if failed else 200)
    event = next(event for event in main.store.all('analytics_events') if event['metrics'].get('input_words') == len(source.split()) and event['status'] == ('failed' if failed else 'completed'))
    assert source not in str(event) and 'prompt' not in event['payload']
    assert event['metrics']['processing_seconds'] >= 0


def test_every_saved_job_is_reachable_across_pages_without_duplicates():
    rows = [job(index, payload={**job()['payload'], 'seed': index}) for index in range(1, 1008)]
    seen = []
    for page in range(1, 52):
        report = build_report(list(reversed(rows)), period='all', current=CURRENT, pages={'recent': page})
        assert report['summary']['completed'] == 1007
        assert report['pagination']['recent']['total'] == 1007
        assert report['pagination']['recent']['total_pages'] == 51
        seen.extend(item['id'] for item in report['recent'])
    assert len(seen) == len(set(seen)) == 1007
    assert set(seen) == {row['id'] for row in rows}
    last = build_report(rows, period='all', current=CURRENT, pages={'recent': 9999})
    assert last['pagination']['recent'] == dict(page=51, page_size=20, total=1007, total_pages=51, start=1001, end=1007)
    assert len(last['recent']) == 7


@pytest.mark.parametrize('count', [1000, 2031])
def test_no_thousand_record_cap_and_distinct_configurations_are_paginated(count):
    rows = [job(index, payload={**job()['payload'], 'model': 'qwen21-full', 'steps': index%80+1, 'guidance': (index//80)*.5}) for index in range(count)]
    report = build_report(rows, period='all', current=CURRENT, pages={'configurations': 2, 'recent': 2})
    assert report['summary']['jobs'] == count
    assert report['pagination']['configurations']['total'] == report['pagination']['recent']['total'] == count
    assert len(report['configurations']) == len(report['recent']) == 20
    first = build_report(rows, period='all', current=CURRENT)
    config_key = lambda item: (item['model'], item['steps'], item['guidance'], item['width'], item['height'])
    assert not ({config_key(item) for item in first['configurations']} & {config_key(item) for item in report['configurations']})
    assert first['summary'] == report['summary']


def test_table_sizes_pages_and_remote_download_totals_are_independent():
    rows = [job(index, payload={**job()['payload'], 'model': f'model-{index%45:02}'}) for index in range(105)]
    rows += [job(index+1000, type='install', payload={'model_id': 'qwen21'}, result={'network_bytes': 2}) for index in range(103)]
    report = build_report(rows, period='all', current=CURRENT, pages={'models': 2, 'downloads': 6}, page_sizes={'recent': 50})
    assert len(report['models']) == 20 and report['pagination']['models']['page'] == 2
    assert len(report['recent']) == 50 and report['pagination']['recent']['page_size'] == 50
    assert len(report['downloads']['recent']) == 3 and report['downloads']['network_bytes'] == 206
    assert report['pagination']['downloads']['total'] == 103
    remote = build_report(rows, period='all', current=CURRENT, local=False)
    assert 'downloads' not in remote and 'downloads' not in remote['pagination']
    empty = build_report([], period='all', current=CURRENT)
    assert empty['pagination']['recent'] == dict(page=1, page_size=20, total=0, total_pages=1, start=0, end=0)


def test_thousand_jobs_survive_database_reopen_and_remain_available_via_api(client, monkeypatch, tmp_path):
    from datetime import timedelta
    from app import config, main, storage
    monkeypatch.setattr(config, 'DATA', tmp_path)
    monkeypatch.setattr(storage, 'DATA', tmp_path)
    persisted = storage.Store()
    created = datetime.now(timezone.utc)-timedelta(days=1)
    for index in range(1, 1002):
        persisted.put('jobs', job(index, created_at=created.isoformat(), payload={**job()['payload'], 'seed': index}))
    persisted.engine.dispose()
    reopened = storage.Store()
    monkeypatch.setattr(main, 'store', reopened)
    try:
        first = client.get('/api/v1/analytics?period=all').json()
        assert first['summary']['completed'] == first['pagination']['recent']['total'] == 1001
        assert len(first['recent']) == 20
        assert first['configurations'][0]['completed'] == 1001  # Identical settings form one configuration.
        last = client.get('/api/v1/analytics?period=all&recent_page=51').json()
        assert last['pagination']['recent']['page'] == 51 and len(last['recent']) == 1
        assert last['recent'][0]['settings']['seed'] == 1
        assert len(reopened.all('jobs')) == 1001
        for query in ('recent_page=0', 'configurations_page=-1', 'models_page_size=19', 'downloads_page_size=101'):
            assert client.get('/api/v1/analytics?'+query).status_code == 422
    finally:
        reopened.engine.dispose()
