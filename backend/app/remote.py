"""Optional password-protected access through a Cloudflare quick tunnel.

Remote access is off unless AICS_TUNNEL_PASSWORD is set. Local requests
(127.0.0.1 / localhost without Cloudflare headers) never need the password.
"""
import hashlib
import hmac
import os
import re
import secrets
import time
from collections import defaultdict, deque

TUNNEL_SUFFIX = '.trycloudflare.com'
COOKIE = 'aics_session'
LOCAL_HOSTS = {'127.0.0.1', 'localhost', 'testserver'}
LOCAL_ORIGINS = {'http://127.0.0.1:8000', 'http://localhost:8000', 'http://127.0.0.1:5173', 'http://localhost:5173', 'http://testserver'}
MAX_FAILURES, WINDOW = 8, 600

_secret = secrets.token_bytes(32)  # sessions end when the studio restarts
_failures: dict[str, deque] = defaultdict(deque)


def password() -> str:
    return os.environ.get('AICS_TUNNEL_PASSWORD', '')


def enabled() -> bool:
    return len(password()) >= 8


def host_of(headers) -> str:
    return headers.get('host', '').split(':')[0].lower()


def is_remote(headers) -> bool:
    # Anything that came through Cloudflare is remote, whatever Host it claims.
    return bool(headers.get('cf-connecting-ip') or headers.get('cf-ray')) or host_of(headers) not in LOCAL_HOSTS


def tunnel_host(host: str) -> bool:
    return host.endswith(TUNNEL_SUFFIX) and len(host) > len(TUNNEL_SUFFIX)


def origin_allowed(headers, origin: str | None) -> bool:
    if not origin:
        return True
    if not is_remote(headers):
        return origin in LOCAL_ORIGINS
    return origin == 'https://' + host_of(headers)


def session_token() -> str:
    return hmac.new(_secret, hashlib.sha256(password().encode()).digest(), hashlib.sha256).hexdigest()


def authenticated(cookies) -> bool:
    return enabled() and hmac.compare_digest(cookies.get(COOKIE, ''), session_token())


def local_only(path: str, method: str) -> bool:
    """Tunnel sessions can create; machine administration stays on localhost."""
    return (path.startswith('/api/v1/system/')
            or path.startswith('/api/v1/models/') and method not in {'GET', 'HEAD'}
            or path == '/api/v1/trash' and method == 'DELETE'
            or path in {'/docs', '/redoc', '/openapi.json', '/docs/oauth2-redirect'})


def visible_job(job):
    return job.get('type') not in {'install', 'unload'}


def public_json(value, key=''):
    """Remove local machine metadata from HTTP and WebSocket tunnel responses."""
    if isinstance(value, dict):
        private = {'storage', 'local_path', 'shared_path', 'revision', 'sha256', 'repository', 'submitter',
                   'traceback', 'validation', 'peak_vram_mb', 'load_seconds', 'comfy_runs', 'comfy_result', 'comfy_prompt_id'}
        return {name: public_json(item, name) for name, item in value.items() if name not in private}
    if isinstance(value, list):
        return [public_json(item, key) for item in value if not isinstance(item, dict) or visible_job(item)]
    if isinstance(value, str):
        if key in {'path', 'remote_path'}:
            return value.replace('\\', '/').rsplit('/', 1)[-1]
        if key in {'error', 'detail', 'stage', 'message'} and re.search(r'(?:[A-Za-z]:[\\/]|\\\\[^\\]+\\)', value):
            return 'This operation needs the Studio owner’s attention.'
        if key in {'error', 'detail', 'stage', 'message'}:
            return value.replace('ComfyUI', 'generation engine')
    return value


def client_ip(headers, fallback: str) -> str:
    return headers.get('cf-connecting-ip') or fallback


def locked_out(ip: str) -> bool:
    attempts = _failures[ip]
    while attempts and attempts[0] < time.monotonic() - WINDOW:
        attempts.popleft()
    return len(attempts) >= MAX_FAILURES


def check_password(ip: str, attempt: str) -> bool:
    if hmac.compare_digest(attempt.encode(), password().encode()):
        _failures.pop(ip, None)
        return True
    _failures[ip].append(time.monotonic())
    return False


LOGIN_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Creative Studio · Sign in</title><style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;background:#141414;color:#ededed;font-family:Arial,sans-serif;padding:16px}
form{width:100%;max-width:340px;background:#1b1b1b;border:1px solid #2b2b2b;border-radius:16px;padding:28px}
h1{font-size:20px;margin:0 0 6px;letter-spacing:-.4px}p{font-size:12px;color:#8a8a8a;margin:0 0 20px;line-height:1.6}
label{font-size:11px;color:#cfcfcf;display:block;margin-bottom:7px}
input{width:100%;padding:11px 12px;border-radius:10px;border:1px solid #363636;background:#202020;color:#fff;font-size:14px;outline:none}
input:focus{border-color:#666}button{width:100%;margin-top:14px;padding:11px;border:0;border-radius:10px;background:#f14aaf;color:#fff;font-weight:600;font-size:13px;cursor:pointer}
button:hover{background:#fa63bc}.error{color:#f1a2ad;font-size:12px;margin:12px 0 0}.brand{font-size:13px;font-weight:700;margin-bottom:22px}.brand span{color:#9a9a9a;font-weight:400}
</style></head><body><form method="post" action="/login"><div class="brand">creative<span>studio</span></div><h1>Sign in</h1>
<p>This studio is running on a private computer. Enter the tunnel password to continue.</p>
<label for="password">Password</label><input id="password" name="password" type="password" autocomplete="current-password" autofocus required>
<button type="submit">Open studio</button>{error}</form></body></html>"""
