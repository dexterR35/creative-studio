import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';

async function apiModule() {
  const source = await readFile(new URL('../src/api.ts', import.meta.url), 'utf8');
  const {outputText} = ts.transpileModule(source, {compilerOptions: {target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext}});
  return import(`data:text/javascript;base64,${Buffer.from(outputText).toString('base64')}#${crypto.randomUUID()}`);
}
const success = (id = 'job-1') => new Response(JSON.stringify({id}), {status: 202});

test('triple submission shares one request, including across rapid remounts', async t => {
  const {api, json} = await apiModule();
  const requests = [];
  let complete;
  t.mock.method(globalThis, 'fetch', (_url, options) => {
    requests.push(options);
    return new Promise(resolve => {complete = resolve;});
  });
  let stamp = 1000;
  t.mock.method(Date, 'now', () => stamp);
  const options = json('POST', {prompt: 'A test'});
  const a = api('/generations', options), b = api('/generations', options), c = api('/generations', options);
  assert.equal(requests.length, 1);
  assert.match(requests[0].headers.get('Idempotency-Key'), /^[a-f0-9]{32}$/);
  complete(success());
  assert.deepEqual(await Promise.all([a, b, c]), [{id: 'job-1'}, {id: 'job-1'}, {id: 'job-1'}]);
  assert.deepEqual(await api('/generations', options), {id: 'job-1'});
  assert.equal(requests.length, 1);
  stamp += 1501;
  const next = api('/generations', options);
  assert.equal(requests.length, 2);
  assert.notEqual(requests[1].headers.get('Idempotency-Key'), requests[0].headers.get('Idempotency-Key'));
  complete(success('job-2'));
  assert.deepEqual(await next, {id: 'job-2'});
});

test('explicit retry after a lost response reuses the same idempotency key', async t => {
  const {api, json} = await apiModule();
  const keys = [];
  t.mock.method(globalThis, 'fetch', async (_url, options) => {
    keys.push(options.headers.get('Idempotency-Key'));
    if (keys.length === 1) throw new TypeError('Connection lost after enqueue');
    return success();
  });
  const options = json('POST', {prompt: 'A test'});
  await assert.rejects(api('/videos', options), /Connection lost/);
  assert.deepEqual(await api('/videos', options), {id: 'job-1'});
  assert.equal(keys[0], keys[1]);
});

test('validation errors show field messages and allow corrected submission', async t => {
  const {api, json, ApiError} = await apiModule();
  const keys = [];
  t.mock.method(globalThis, 'fetch', async (_url, options) => {
    keys.push(options.headers.get('Idempotency-Key'));
    if (keys.length === 1) return new Response(JSON.stringify({detail: [{loc: ['body', 'seed'], msg: 'Use a whole number.', input: 'private input'}]}), {status: 422});
    return success();
  });
  const options = json('POST', {seed: 0});
  await assert.rejects(api('/upscales', options), error => error instanceof ApiError && error.status === 422 && error.message === 'seed: Use a whole number.');
  await api('/upscales', options);
  assert.notEqual(keys[0], keys[1]);
});

test('all GPU submission routes are guarded; ordinary saves remain independent', async t => {
  const {api, json} = await apiModule();
  let calls = 0;
  t.mock.method(globalThis, 'fetch', async () => {calls++; return success();});
  for (const route of ['/editing', '/editing/variations', '/editing/remove-background', `/generations/${'a'.repeat(32)}/regenerate`, '/models/flux3-klein/install', '/models/sdxl/unload']) {
    const before = calls;
    await Promise.all([api(route, json('POST', {})), api(route, json('POST', {})), api(route, json('POST', {}))]);
    assert.equal(calls-before, 1, route);
  }
  const before = calls;
  await Promise.all([api('/documents/one', json('PATCH', {})), api('/documents/one', json('PATCH', {}))]);
  assert.equal(calls-before, 2);
});

test('non-finite inputs are rejected before serialization or fetch', async () => {
  const {json} = await apiModule();
  for (const value of [NaN, Infinity, -Infinity]) assert.throws(() => json('POST', {seed: value}), /seed: Enter a valid number/);
});
