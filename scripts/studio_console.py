"""Local Studio job console. Closing this monitor never stops generation jobs."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import http.cookiejar
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import unicodedata
import webbrowser
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import build_opener, HTTPCookieProcessor, ProxyHandler
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
ZONE = ZoneInfo('Europe/Bucharest')
ACTIVE = {'queued', 'running', 'cancelling'}
OPENER = build_opener(ProxyHandler({}), HTTPCookieProcessor(http.cookiejar.CookieJar()))


def clean(value, limit=300):
    return ''.join(' ' if ch in '\r\n\t' else ch for ch in str(value) if ch in '\r\n\t' or not unicodedata.category(ch).startswith('C'))[:limit]


def when(value):
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(ZONE).strftime('%d %b %H:%M:%S')
    except (ValueError, AttributeError):
        return '--'


def seconds(value):
    if value is None: return '--'
    value = max(0, int(value))
    return f'{value//3600:d}h {value%3600//60:02d}m {value%60:02d}s' if value >= 3600 else f'{value//60:d}m {value%60:02d}s'


def tokens(value):
    return f'{value:,}' if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 'not reported'


def job_lines(job):
    status = {'completed': 'SUCCESS', 'failed': 'FAILED', 'cancelled': 'CANCELLED'}.get(job['status'], job['status'].upper())
    source = job.get('submitter') or {}
    params = job.get('parameters') or {}
    who = source.get('label', 'Not recorded')
    if source.get('client_ip'): who += ' @ ' + source['client_ip']
    settings = ' | '.join(f'{key}={clean(params[key],80)}' for key in ('steps','guidance','seed','width','height','duration','fps','factor','generate_audio') if params.get(key) is not None)
    if params.get('reference_ids'): settings += f" | references={len(params['reference_ids'])}"
    if params.get('mask_id'): settings += ' | masked fill'
    if params.get('asset_id') and job.get('type')=='video': settings += ' | start frame supplied'
    if params.get('last_frame_id'): settings += ' | end frame supplied'
    lines = [f"[{when(job.get('completed_at') or job.get('started_at') or job.get('created_at'))}] {status} {clean(job['id'],12)} | {clean(job.get('type'))}",
             f"  Who: {clean(who)}", f"  Model: {clean(job.get('model_name') or job.get('model'))}"]
    if settings: lines.append('  Settings: '+settings)
    lines += [f"  Submitted: {when(job.get('created_at'))} | Start: {when(job.get('started_at'))} | End: {when(job.get('completed_at'))}",
              f"  Processing: {seconds(job.get('elapsed_seconds'))} | Queue wait: {seconds(job.get('wait_seconds'))}",
              f"  Tokens input/output: {tokens(job.get('input_tokens'))} / {tokens(job.get('output_tokens'))}"]
    if job.get('stage'): lines.append('  Stage: '+clean(job['stage']))
    if job.get('peak_vram_mb') is not None: lines.append('  Peak VRAM: '+clean(job['peak_vram_mb'])+' MB')
    if job.get('input_words') is not None: lines.append(f"  Words input/output: {job['input_words']} / {job.get('output_words') if job.get('output_words') is not None else '--'}")
    if job.get('error'): lines.append('  Error: '+clean(job['error'],1200))
    if params.get('prompt'): lines.append('  Prompt: '+clean(params['prompt'],160))
    return lines


def overview(snapshot):
    counts = snapshot.get('counts') or {}
    running = ', '.join(clean(job['model_name'],55) for job in snapshot.get('running',[])) or 'idle'
    return (f"[{when(snapshot.get('generated_at'))}] Running: {running} | Queue: {len(snapshot.get('queue',[]))} | "
            f"Success: {counts.get('completed',0):,} | Failed: {counts.get('failed',0):,} | Cancelled: {counts.get('cancelled',0):,}\n"
            f"  Recorded tokens input/output: {tokens(snapshot.get('tokens',{}).get('input'))} / {tokens(snapshot.get('tokens',{}).get('output'))}")


def queue_lines(snapshot):
    lines = ['QUEUE (worker order; prompt requests without a number are waiting for the GPU lock)']
    for job in snapshot.get('queue',[]):
        position = str(job.get('queue_position') or 'GPU wait')
        source = job.get('submitter') or {}
        lines.append(f"  {position:>8} | {clean(job['id'],8)} | {clean(job['model_name'],55)} | {clean(source.get('label','Not recorded'))} | waited {seconds(job.get('wait_seconds'))}")
    if not snapshot.get('queue'): lines.append('  Empty')
    return lines


class Watcher:
    def __init__(self):
        self.seen = {}
        self.queue = None
        self.heartbeat = 0
        self.initialized = False

    def update(self, snapshot, current=None):
        current = time.monotonic() if current is None else current
        lines = []
        initial = not self.initialized
        self.initialized = True
        if initial and snapshot.get('recent'):
            lines.append('RECENT RESULTS (latest 3; --once shows more)')
            for job in snapshot['recent'][:3]: lines += job_lines(job) + ['']
        for job in [*snapshot.get('recent',[])[::-1], *snapshot.get('running',[]), *snapshot.get('queue',[])]:
            state = (job['status'], job.get('stage'), int(job.get('progress') or 0)//5)
            previous = self.seen.get(job['id'])
            if previous != state:
                if previous is None or previous[0] != state[0] or state[0] not in ACTIVE:
                    if not initial or state[0] in ACTIVE:
                        lines += job_lines(job) + ['']
                elif state[0] in {'running','cancelling'}:
                    lines.append(f"[{when(snapshot.get('generated_at'))}] {state[0].upper()} {clean(job['id'],8)} | {clean(job['model_name'],55)} | {job.get('progress',0)}% | {clean(job.get('stage',''))} | elapsed {seconds(job.get('elapsed_seconds'))}")
                self.seen[job['id']] = state
        queued = tuple((job['id'],job.get('queue_position'),job['status']) for job in snapshot.get('queue',[]))
        if queued != self.queue:
            lines += queue_lines(snapshot)
            self.queue = queued
        if current-self.heartbeat >= 15 or initial:
            lines.append(overview(snapshot))
            self.heartbeat = current
        return '\n'.join(lines)


def validate_url(value):
    parts = urlparse(value)
    if parts.scheme != 'http' or parts.hostname not in {'127.0.0.1', 'localhost', '::1'} or parts.username or parts.password or parts.path not in {'','/'} or parts.query or parts.fragment:
        raise ValueError('The console connects only to a local Studio URL, such as http://127.0.0.1:8000.')
    return value.rstrip('/')


def get_json(url):
    with OPENER.open(url, timeout=4) as response:
        return json.load(response)


@contextmanager
def startup_lock(folder):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder/'studio-launch.lock').open('a+b') as handle:
        if handle.tell()==0: handle.write(b'0'); handle.flush()
        handle.seek(0)
        if os.name == 'nt':
            import msvcrt
            try: msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error: raise RuntimeError('Another Studio launcher is starting. Wait a moment, then open Monitor Studio.cmd.') from error
            try: yield
            finally: handle.seek(0); msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX|fcntl.LOCK_NB)
            try: yield
            finally: fcntl.flock(handle, fcntl.LOCK_UN)


def ensure_server(base):
    if base != 'http://127.0.0.1:8000':
        raise ValueError('--start uses http://127.0.0.1:8000. Other local URLs are attach-only.')
    data = Path(os.environ.get('AICS_DATA_DIR', ROOT/'AIStudioData')).resolve()
    logs = data/'logs'
    with startup_lock(logs):
        try:
            health = get_json(base+'/api/v1/health')
        except HTTPError as error:
            raise RuntimeError('Port 8000 is already serving another application. Nothing was stopped.') from error
        except (URLError, TimeoutError) as error:
            if not isinstance(getattr(error, 'reason', error), ConnectionRefusedError):
                raise RuntimeError('Studio did not respond on port 8000. Check whether it is already running.') from error
            if not (ROOT/'frontend/dist/index.html').is_file(): raise RuntimeError('Build the Studio interface before starting.')
            name = datetime.now(ZONE).strftime('studio-%Y%m%d-%H%M%S.log')
            with (logs/name).open('a',encoding='utf-8') as log:
                process = subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--app-dir','backend','--host','127.0.0.1','--port','8000'],
                    cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                    env={**os.environ,'PYTHONIOENCODING':'utf-8'}, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),
                    start_new_session=os.name!='nt')
            print('Starting Studio. Server log: '+name,flush=True)
            for _ in range(80):
                if process.poll() is not None: raise RuntimeError('Studio could not start. See '+str(logs/name))
                try:
                    health = get_json(base+'/api/v1/health')
                    break
                except (URLError,TimeoutError): time.sleep(.25)
            else: raise RuntimeError('Studio is still starting. Reopen Monitor Studio.cmd in a moment.')
        if Path(health.get('storage','')).resolve() != data or health.get('status') != 'ok':
            raise RuntimeError('That server belongs to a different Studio data folder. Nothing was stopped.')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--start',action='store_true',help='Start Studio if offline, then monitor; never replace a running server.')
    group.add_argument('--attach',action='store_true',help='Monitor the existing server without changing it.')
    parser.add_argument('--url',default='http://127.0.0.1:8000')
    parser.add_argument('--once',action='store_true',help='Print the current queue, running jobs and recent results, then exit.')
    parser.add_argument('--json',action='store_true',help='Print one full JSON snapshot, then exit.')
    parser.add_argument('--interval',type=float,default=1)
    parser.add_argument('--open-browser',action='store_true',help='Open Creative Studio in the browser.')
    args=parser.parse_args(argv)
    if not .25<=args.interval<=30: parser.error('Interval must be between 0.25 and 30 seconds.')
    try:
        base=validate_url(args.url)
        if args.start: ensure_server(base)
        if args.open_browser: webbrowser.open(base+'/')
        if not args.json:
            print('creativestudio | LIVE LOCAL CONSOLE | Europe/Bucharest\n'+base+'\nClosing this console keeps Studio and its jobs running. Ctrl+C exits the monitor.\nSubmitters are local/tunnel browser sessions + IP. Tokens: actual reports only; image/video diffusion uses steps.\n',flush=True)
        watcher=Watcher(); offline=None
        while True:
            try:
                snapshot=get_json(base+'/api/v1/system/console')
                if args.json: print(json.dumps(snapshot,ensure_ascii=True,indent=2));return 0
                if snapshot.get('version')!=1: raise RuntimeError('Unsupported console API version.')
                if args.once:
                    print(overview(snapshot));print('\n'.join(queue_lines(snapshot)))
                    for job in [*snapshot.get('running',[]),*snapshot.get('queue',[]),*snapshot.get('recent',[])[:10]]: print('\n'+'\n'.join(job_lines(job)))
                    return 0
                if offline: print('Studio reconnected.',flush=True);offline=None
                output=watcher.update(snapshot)
                if output: print(output,flush=True)
            except HTTPError as error:
                if error.code==404:
                    print('Restart Studio after active jobs finish to enable the local console API.',file=sys.stderr);return 2
                raise
            except (URLError,TimeoutError) as error:
                if args.once or args.json: print('Studio is offline or restarting.',file=sys.stderr);return 2
                message=type(error).__name__
                if offline!=message: print('Waiting for Studio to reconnect. No jobs were stopped.',flush=True);offline=message
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print('\nMonitor closed. Studio and its jobs are still running.');return 0
    except (ValueError,RuntimeError,HTTPError,OSError) as error:
        print(clean(error,1200),file=sys.stderr);return 2


if __name__=='__main__':
    if hasattr(sys.stdout,'reconfigure'): sys.stdout.reconfigure(encoding='utf-8',errors='replace')
    sys.exit(main())
