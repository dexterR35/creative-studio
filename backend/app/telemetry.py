"""Local-console telemetry. Submitter details are never public tunnel metadata."""
from collections import Counter
from contextvars import ContextVar
from datetime import datetime, timezone
import hashlib
import hmac
import ipaddress
import re
import secrets

from .analytics import ACTIVE, elapsed, model_id, stamp
from .model_catalog import CATALOG

CLIENT_COOKIE = 'aics_client'
_signing_key = secrets.token_bytes(32)
_submitter = ContextVar('studio_submitter', default=None)


def request_submitter(request, remote):
    token = request.cookies.get(CLIENT_COOKIE, '')
    client, _, signature = token.partition('.')
    expected = hmac.new(_signing_key, client.encode(), hashlib.sha256).hexdigest()
    valid = bool(re.fullmatch('[a-f0-9]{32}', client)) and hmac.compare_digest(signature, expected)
    if not valid:
        client = secrets.token_hex(16)
        token = client + '.' + hmac.new(_signing_key, client.encode(), hashlib.sha256).hexdigest()
    external = remote.is_remote(request.headers)
    raw_ip = remote.client_ip(request.headers, request.client.host if request.client else 'unknown') if external else (request.client.host if request.client else 'unknown')
    try:
        address = str(ipaddress.ip_address(raw_ip))
    except ValueError:
        address = 'unknown'
    source = {'channel': 'tunnel' if external else 'local', 'client_id': client[:8], 'client_ip': address,
              'label': ('Tunnel' if external else 'Local') + ' browser ' + client[:8]}
    return source, token if not valid else None


def current_submitter():
    return dict(_submitter.get() or {'channel': 'internal', 'label': 'Local service', 'client_id': None, 'client_ip': None})


async def attributed_response(request, call_next, remote):
    source, cookie = request_submitter(request, remote)
    context = _submitter.set(source)
    try:
        response = await call_next(request)
    finally:
        _submitter.reset(context)
    if cookie:
        response.set_cookie(CLIENT_COOKIE, cookie, httponly=True, secure=remote.is_remote(request.headers), samesite='strict', max_age=12*60*60)
    return response


def token_count(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def console_snapshot(jobs, events=(), *, queue_order=(), loaded_model=None, current=None):
    current = current or datetime.now(timezone.utc)
    records = [item for item in [*jobs, *events] if not item.get('trashed_at')]
    def order(item):
        return (stamp(item.get('created_at')) or datetime.min.replace(tzinfo=timezone.utc), item.get('id', ''))
    def view(item):
        payload, metrics = item.get('payload') or {}, item.get('metrics') or {}
        started, created = stamp(item.get('started_at')), stamp(item.get('created_at'))
        running = item.get('status') in {'running', 'cancelling'} and started is not None
        wait_end = (started or current) if item.get('status') in ACTIVE else started
        id = model_id(item)
        aliases = {'birefnet-hr': 'BiRefNet HR', 'birefnet-matting': 'BiRefNet Matting', 'other': 'Cache / service'}
        return dict(id=item['id'], type=item.get('type'), status=item.get('status'), stage=item.get('stage', ''), progress=item.get('progress', 0),
                    model=id, model_name=CATALOG.get(id, {}).get('name', aliases.get(id, id)),
                    submitter=item.get('submitter') or {'label': 'Not recorded (older job)', 'channel': 'unknown', 'client_ip': None},
                    created_at=item.get('created_at'), started_at=item.get('started_at'), completed_at=item.get('completed_at'),
                    elapsed_seconds=max(0, (current-started).total_seconds()) if running else elapsed(item),
                    wait_seconds=max(0, (wait_end-created).total_seconds()) if wait_end and created else None,
                    parameters=payload, error=item.get('error'), peak_vram_mb=metrics.get('peak_vram_mb'),
                    input_tokens=token_count(metrics.get('input_tokens')), output_tokens=token_count(metrics.get('output_tokens')),
                    input_words=metrics.get('input_words'), output_words=metrics.get('output_words'))
    active = [item for item in records if item.get('status') in ACTIVE]
    running = [item for item in active if item.get('status') == 'running' or item.get('status') == 'cancelling' and item.get('started_at')]
    running_ids = {item['id'] for item in running}
    pending = [item for item in active if item['id'] not in running_ids]
    pending_ids = {item['id'] for item in pending}
    positions = {id: index for index, id in enumerate(id for id in queue_order if id in pending_ids)}
    pending.sort(key=lambda item: (positions.get(item['id'], len(positions)), order(item)))
    queued = []
    for item in pending:
        row = view(item)
        row['queue_position'] = positions.get(item['id'], -1)+1 if item['id'] in positions else None
        queued.append(row)
    recent = sorted((item for item in records if item.get('status') in {'completed', 'failed', 'cancelled'}),
                    key=lambda item: (stamp(item.get('completed_at')) or order(item)[0], item['id']), reverse=True)[:50]
    inputs = [value for item in records if (value := token_count((item.get('metrics') or {}).get('input_tokens'))) is not None]
    outputs = [value for item in records if (value := token_count((item.get('metrics') or {}).get('output_tokens'))) is not None]
    return dict(version=1, generated_at=current.isoformat(), loaded_model=loaded_model,
                counts=dict(Counter(item.get('status', 'unknown') for item in records)), total=len(records),
                running=[view(item) for item in sorted(running, key=order)], queue=queued, recent=[view(item) for item in recent],
                tokens={'input': sum(inputs) if inputs else None, 'output': sum(outputs) if outputs else None},
                note='Submitters are browser sessions, not named accounts. Token counts are shown only when reported by the model.')
