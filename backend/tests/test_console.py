from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from urllib.error import URLError

import pytest
from app import remote, telemetry

CURRENT = datetime(2026, 11, 3, 12, tzinfo=timezone.utc)


def record(index=1, **values):
    return dict(id=str(index).zfill(32), type='generation', status='queued', stage='Waiting for worker', progress=0,
                created_at='2026-11-03T11:59:00+00:00', payload={'model':'qwen21-full','prompt':'A test room','steps':40,'guidance':1,'seed':42},
                metrics={}, **values)


def test_browser_identity_is_stable_signed_and_channel_specific():
    request=SimpleNamespace(cookies={}, headers={'host':'127.0.0.1'}, client=SimpleNamespace(host='127.0.0.1'))
    source, cookie=telemetry.request_submitter(request,remote)
    assert source['channel']=='local' and source['client_ip']=='127.0.0.1'
    request.cookies={telemetry.CLIENT_COOKIE:cookie}
    same, replacement=telemetry.request_submitter(request,remote)
    assert same==source and replacement is None
    request.cookies={telemetry.CLIENT_COOKIE:'a'*32+'.forged'}
    forged, replacement=telemetry.request_submitter(request,remote)
    assert replacement and forged['client_id']!='a'*8
    request.headers={'host':'sample.trycloudflare.com','cf-connecting-ip':'203.0.113.8'}
    external,_=telemetry.request_submitter(request,remote)
    assert external['channel']=='tunnel' and external['client_ip']=='203.0.113.8'


def test_submission_source_is_persisted_but_hidden_from_tunnel(client,monkeypatch):
    from app import main
    from app.runtime import Runtime
    idle=Runtime(main.store)  # No worker is started; these tests never load GPU models.
    monkeypatch.setattr(main,'runtime',idle)
    local=client.post('/api/v1/generations',json={'model':'qwen21','prompt':'A room'}).json()
    assert local['submitter']['channel']=='local'
    same=client.post('/api/v1/generations',json={'model':'qwen21','prompt':'Another room'}).json()
    assert same['submitter']['client_id']==local['submitter']['client_id']
    assert main.store.get('jobs',local['id'])['submitter']==local['submitter']
    monkeypatch.setenv('AICS_TUNNEL_PASSWORD','console-test-password')
    headers={'host':'sample.trycloudflare.com','cf-connecting-ip':'203.0.113.8','cookie':f'{remote.COOKIE}={remote.session_token()}'}
    public=client.post('/api/v1/generations',headers=headers,json={'model':'qwen21','prompt':'Remote room'})
    assert public.status_code==202 and 'submitter' not in public.json()
    stored=main.store.get('jobs',public.json()['id'])
    assert stored['submitter']['channel']=='tunnel' and stored['submitter']['client_ip']=='203.0.113.8'
    assert client.get('/api/v1/system/console',headers=headers).status_code==403
    assert 'submitter' not in client.get('/api/v1/jobs/'+stored['id'],headers=headers).json()
    console=client.get('/api/v1/system/console').json()
    assert any(job['id']==stored['id'] and job['submitter']['client_ip']=='203.0.113.8' for job in console['queue'])
    main.store.update('jobs',stored['id'],status='completed')
    with client.websocket_connect('/ws/jobs/'+stored['id'],headers={**headers,'origin':'https://sample.trycloudflare.com'}) as socket:
        assert 'submitter' not in socket.receive_json()
    assert client.post('/api/v1/generations',json={'prompt':'Invalid spoof','submitter':{'label':'owner'}}).status_code==422


def test_concurrent_requests_keep_submitters_isolated_and_clear_context():
    import asyncio
    from starlette.responses import Response
    observed={}
    async def run():
        async def next_response(request):
            first=telemetry.current_submitter()
            await asyncio.sleep(0)
            second=await asyncio.to_thread(telemetry.current_submitter)
            observed[request.client.host]=(first,second)
            return Response('ok')
        local=SimpleNamespace(cookies={},headers={'host':'127.0.0.1'},client=SimpleNamespace(host='127.0.0.1'))
        external=SimpleNamespace(cookies={},headers={'host':'test.trycloudflare.com','cf-connecting-ip':'203.0.113.8'},client=SimpleNamespace(host='192.0.2.1'))
        await asyncio.gather(telemetry.attributed_response(local,next_response,remote),telemetry.attributed_response(external,next_response,remote))
        assert telemetry.current_submitter()['channel']=='internal'
    asyncio.run(run())
    assert observed['127.0.0.1'][0]==observed['127.0.0.1'][1]
    assert observed['192.0.2.1'][0]==observed['192.0.2.1'][1]
    assert observed['127.0.0.1'][0]['channel']=='local' and observed['192.0.2.1'][0]['channel']=='tunnel'


def test_console_queue_uses_worker_order_excludes_running_slot_and_handles_gpu_waiters():
    running=record(1); running.update(status='running', started_at='2026-11-03T11:59:10+00:00')
    second, third=record(2),record(3)
    prompt=record(4);prompt.update(type='prompt',payload={'model':'flux3-prompt-upsampler'})
    finished=record(5);finished.update(status='completed',completed_at=CURRENT.isoformat(),metrics={'processing_seconds':30})
    snapshot=telemetry.console_snapshot([running,second,third,finished],[prompt],queue_order=[running['id'],third['id'],second['id']],current=CURRENT)
    assert [item['id'] for item in snapshot['queue']]==[third['id'],second['id'],prompt['id']]
    assert [item['queue_position'] for item in snapshot['queue']]==[1,2,None]
    assert snapshot['running'][0]['elapsed_seconds']==50
    assert snapshot['running'][0]['wait_seconds']==10
    assert snapshot['recent'][0]['elapsed_seconds']==30 and snapshot['counts']['completed']==1


def test_tokens_are_measured_not_estimated_from_words_and_totals_use_all_saved_jobs():
    jobs=[]
    for index in range(1200):
        item=record(index);item.update(status='completed',completed_at=CURRENT.isoformat(),metrics={'input_words':100,'output_words':200});jobs.append(item)
    event=record(2000);event.update(type='prompt',status='completed',completed_at=CURRENT.isoformat(),metrics={'input_tokens':123,'output_tokens':456})
    report=telemetry.console_snapshot(jobs,[event],current=CURRENT)
    assert report['total']==report['counts']['completed']==1201
    assert report['tokens']=={'input':123,'output':456}
    old=telemetry.console_snapshot(jobs,current=CURRENT)
    assert old['tokens']=={'input':None,'output':None}
    assert all(row['input_tokens'] is None for row in old['recent'])
    assert telemetry.token_count(True) is None and telemetry.token_count(-1) is None and telemetry.token_count(0)==0


@pytest.fixture
def console():
    path=Path(__file__).resolve().parents[2]/'scripts/studio_console.py'
    spec=importlib.util.spec_from_file_location('test_studio_console',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def test_console_stream_reports_success_failure_and_end_times_without_terminal_injection(console):
    queued=record(1,submitter={'label':'Tunnel browser abc12345','client_ip':'203.0.113.8'})
    watcher=console.Watcher()
    snapshot=telemetry.console_snapshot([queued],current=CURRENT)
    first=watcher.update(snapshot,current=100)
    assert 'Who: Tunnel browser abc12345 @ 203.0.113.8' in first and 'QUEUED' in first
    assert watcher.update(snapshot,current=101)==''
    running={**queued,'status':'running','started_at':CURRENT.isoformat(),'stage':'Sampling 1 / 40','progress':5}
    assert 'RUNNING' in watcher.update(telemetry.console_snapshot([running],current=CURRENT+timedelta(seconds=1)),current=102)
    success={**running,'status':'completed','completed_at':(CURRENT+timedelta(seconds=10)).isoformat(),'metrics':{'processing_seconds':10}}
    output=watcher.update(telemetry.console_snapshot([success],current=CURRENT+timedelta(seconds=10)),current=103)
    assert 'SUCCESS' in output and 'End: 03 Nov 14:00:10' in output and 'Processing: 0m 10s' in output
    failure={**success,'id':'f'*32,'status':'failed','error':'Failure\x1b[2J\nforged status'}
    output='\n'.join(console.job_lines(telemetry.console_snapshot([failure],current=CURRENT)['recent'][0]))
    assert 'FAILED' in output and '\x1b' not in output and '\nforged' not in output


@pytest.mark.parametrize('url',['https://example.com','http://192.0.2.1:8000','http://owner:secret@localhost:8000','http://127.0.0.1:8000/path'])
def test_monitor_only_connects_locally(console,url):
    with pytest.raises(ValueError):console.validate_url(url)


def test_start_attaches_to_existing_studio_without_spawning_or_stopping_it(console,monkeypatch,tmp_path):
    monkeypatch.setenv('AICS_DATA_DIR',str(tmp_path))
    monkeypatch.setattr(console,'get_json',lambda url:{'status':'ok','storage':str(tmp_path)})
    monkeypatch.setattr(console.subprocess,'Popen',lambda *a,**k:pytest.fail('An existing Studio must never be replaced'))
    console.ensure_server('http://127.0.0.1:8000')
    monkeypatch.setattr(console,'get_json',lambda url:{'status':'ok','storage':str(tmp_path/'other')})
    with pytest.raises(RuntimeError,match='different Studio data'):console.ensure_server('http://127.0.0.1:8000')


def test_start_launches_hidden_backend_with_standard_loopback_arguments(console,monkeypatch,tmp_path):
    monkeypatch.setenv('AICS_DATA_DIR',str(tmp_path))
    calls=[]
    def get(url):
        calls.append(url)
        if len(calls)==1:raise URLError(ConnectionRefusedError())
        return {'status':'ok','storage':str(tmp_path)}
    captured={}
    def spawn(args,**kwargs):captured.update(args=args,**kwargs);return SimpleNamespace(poll=lambda:None)
    monkeypatch.setattr(console,'get_json',get)
    monkeypatch.setattr(console.subprocess,'Popen',spawn)
    console.ensure_server('http://127.0.0.1:8000')
    assert captured['args'][-4:]==['--host','127.0.0.1','--port','8000']
    assert captured['stdin']==console.subprocess.DEVNULL
    assert captured['creationflags']==getattr(console.subprocess,'CREATE_NO_WINDOW',0)


@pytest.mark.parametrize('error',[TimeoutError(), URLError(TimeoutError())])
def test_start_does_not_launch_a_second_server_after_health_timeout(console,monkeypatch,tmp_path,error):
    monkeypatch.setenv('AICS_DATA_DIR',str(tmp_path))

    def timed_out(url):
        raise error

    monkeypatch.setattr(console,'get_json',timed_out)
    monkeypatch.setattr(console.subprocess,'Popen',lambda *a,**k:pytest.fail('The port may already be in use'))
    with pytest.raises(RuntimeError,match='Studio did not respond on port 8000'):
        console.ensure_server('http://127.0.0.1:8000')


def test_once_mode_prints_recorded_tokens_and_all_queue_entries(console,monkeypatch,capsys):
    jobs=[record(index) for index in range(32)]
    event=record(99);event.update(type='prompt',status='completed',completed_at=CURRENT.isoformat(),metrics={'input_tokens':12,'output_tokens':34})
    snapshot=telemetry.console_snapshot(jobs,[event],queue_order=[job['id'] for job in jobs],current=CURRENT)
    monkeypatch.setattr(console,'get_json',lambda url:snapshot)
    assert console.main(['--once'])==0
    output=capsys.readouterr().out
    assert 'Queue: 32' in output and '12 / 34' in output and 'End: 03 Nov 14:00:00' in output
    assert output.count('waited ')==32


def test_prompt_route_persists_usage_for_local_console(client,monkeypatch):
    from app import main
    monkeypatch.setattr(main.prompts,'expand',lambda *args, **kwargs:{'provider':'flux3','prompt':'A detailed image description with soft lighting and natural textures.','input_tokens':87,'output_tokens':123})
    response=client.post('/api/v1/prompts/expand',json={'prompt':'Console token test'})
    assert response.status_code==200
    event=next(item for item in main.store.all('analytics_events') if item['metrics'].get('input_tokens')==87)
    assert event['metrics']['output_tokens']==123 and event['submitter']['channel']=='local'
