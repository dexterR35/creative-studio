"""Serialize enqueue operations, replay retries and limit accidental request bursts."""
import hashlib
import json
import re
import threading
import time
from collections import deque
from fastapi import HTTPException
from starlette.responses import JSONResponse


class SubmissionBodyLimit:
    """Bound job JSON while streaming, before parsing it into Python objects."""
    paths = re.compile(r'/api/v1/(?:generations(?:/[a-f0-9]{32}/regenerate)?|videos|upscales|editing(?:/variations|/remove-background)?|prompts/expand)')
    limit = 128 * 1024

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or scope['method'] != 'POST' or not self.paths.fullmatch(scope['path']):
            return await self.app(scope, receive, send)
        headers = dict(scope['headers'])
        try:
            declared = int(headers.get(b'content-length', b'0'))
            if declared < 0:
                raise ValueError()
        except ValueError:
            return await JSONResponse({'detail': 'Invalid request length.'}, status_code=400)(scope, receive, send)
        if declared > self.limit:
            return await JSONResponse({'detail': 'Submission is too large. Limit: 128 KB.'}, status_code=413)(scope, receive, send)
        size = 0
        async def limited_receive():
            nonlocal size
            message = await receive()
            size += len(message.get('body', b''))
            if size > self.limit:
                raise HTTPException(413, 'Submission is too large. Limit: 128 KB.')
            return message
        return await self.app(scope, limited_receive, send)


class SubmissionGuard:
    def __init__(self, store, *, clock=time.monotonic, wall_clock=time.time):
        self.store = store
        self.clock, self.wall_clock = clock, wall_clock
        self.lock = threading.RLock()
        self.recent = {}
        self.rates = {}
        self.cleaned_at = 0

    def run(self, scope, operation, payload, key, submit):
        if key is not None and not re.fullmatch(r'[A-Za-z0-9_-]{16,100}', key):
            raise HTTPException(422, 'Invalid submission key. Refresh the page and try again.')
        fingerprint = hashlib.sha256(json.dumps([operation, payload], sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()).hexdigest()
        record_id = hashlib.sha256(f'{scope}:{key}'.encode()).hexdigest() if key else None
        # Enqueue and reservation must happen together, including variation batches.
        # This never holds the GPU lock or waits for inference.
        with self.lock:
            stamp, wall = self.clock(), self.wall_clock()
            if wall - self.cleaned_at > 60:
                for item in self.store.all('submissions'):
                    if item['expires_at'] <= wall:
                        self.store.delete('submissions', item['id'])
                self.cleaned_at = wall
            if record_id:
                record = self.store.get('submissions', record_id)
                if record and record['expires_at'] > wall:
                    if record['fingerprint'] != fingerprint:
                        raise HTTPException(409, 'This submission key was already used with different settings. Start a new action.')
                    return record['response']
            self.recent = {k: v for k, v in self.recent.items() if stamp-v[0] < 1.5}
            duplicate = self.recent.get((scope, fingerprint))
            if duplicate:
                response = duplicate[1]
            else:
                self.rates = {k: deque(t for t in times if stamp-t < 10) for k, times in self.rates.items() if times and stamp-times[-1] < 10}
                times = self.rates.setdefault(scope, deque())
                if len(times) >= 10:
                    raise HTTPException(429, 'Too many submissions. Wait a few seconds before trying again.', headers={'Retry-After': '10'})
                response = submit()
                times.append(stamp)
                self.recent[(scope, fingerprint)] = (stamp, response)
            if record_id:
                self.store.put('submissions', {'id': record_id, 'fingerprint': fingerprint, 'response': response, 'expires_at': wall+86400})
            return response
