"""Video settings reach the actual native calls without loading model weights."""
import importlib.util
import json
from pathlib import Path
import runpy
import sys
from types import ModuleType, SimpleNamespace

import numpy as np
from PIL import Image
import pytest

from app.schemas import VideoGeneration

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize('model,duration', [('h3', 15), ('ltx25', 20), ('h3', .2), ('ltx25', .2)])
def test_video_duration_limits_accept_long_clips_and_short_previews(model, duration):
    assert VideoGeneration(model=model, prompt='A moving ocean wave', duration=duration).duration == duration


@pytest.mark.parametrize('model,duration', [('h3', 15.1), ('ltx25', 20.1)])
def test_video_duration_limits_reject_values_beyond_each_model(model, duration):
    with pytest.raises(ValueError):
        VideoGeneration(model=model, prompt='A moving ocean wave', duration=duration)


def test_video_frame_rates_and_reference_frames_are_model_specific():
    old = VideoGeneration(prompt='A moving ocean wave')
    assert (old.fps, old.generate_audio, old.last_frame_id) == (24, True, None)
    assert VideoGeneration(model='ltx25', prompt='A wave', fps=25, generate_audio=False).fps == 25
    assert VideoGeneration(prompt='A wave', last_frame_id='a'*32).last_frame_id == 'a'*32
    for values in ({'model': 'h3', 'fps': 25}, {'model': 'ltx25', 'fps': 30},
                   {'model': 'ltx25', 'last_frame_id': 'a'*32}, {'model': 'ltx25', 'asset_id': 'a'*32},
                   {'model': 'h3', 'last_frame_id': '../image.png'}):
        with pytest.raises(ValueError):
            VideoGeneration(prompt='A wave', **values)


@pytest.fixture
def native_modules(monkeypatch):
    """Replace only native inference modules; execute the real worker orchestration."""
    calls = {}

    def module(name, **attributes):
        result = ModuleType(name)
        result.__path__ = []
        result.__dict__.update(attributes)
        monkeypatch.setitem(sys.modules, name, result)
        parent, _, child = name.rpartition('.')
        if parent in sys.modules:
            monkeypatch.setattr(sys.modules[parent], child, result, raising=False)
        return result

    def node(function):
        return SimpleNamespace(execute=function)

    def create_video(images, fps, audio=None):
        calls['encoded_fps'] = fps
        calls['encoded_audio'] = audio
        return [SimpleNamespace(save_to=lambda path, **kwargs: Path(path).write_bytes(b'mock-mp4'))]

    def h3_condition(clip, vae, prompt, width, height, length, **references):
        calls['h3'] = {'length': length, **references}
        return SimpleNamespace(result=('positive', 'latent'))

    def ltx_condition(positive, negative, fps):
        calls['conditioning_fps'] = fps
        return SimpleNamespace(result=(positive, negative))

    def ltx_video(width, height, frames, batch):
        calls['latent_frames'] = frames
        calls['ltx_size'] = (width, height)
        return ['video']

    def ltx_audio(frames, fps, batch, vae):
        calls['audio_frames'] = frames
        calls['audio_fps'] = fps
        return ['audio']

    def decode_audio(*args):
        calls['audio_decodes'] = calls.get('audio_decodes', 0) + 1
        return ['soundtrack']

    def decode_ltx(*args):
        width, height = calls['ltx_size']
        return [SimpleNamespace(shape=(calls['latent_frames'], height*2, width*2, 3))]

    module('torch', set_grad_enabled=lambda value: None, from_numpy=lambda value: value,
           cuda=SimpleNamespace(max_memory_allocated=lambda: 0))
    module('comfy')
    module('comfy.options', enable_args_parsing=lambda: None)
    module('comfy.utils', set_progress_bar_global_hook=lambda hook: None)
    module('comfy.model_management', unload_all_models=lambda: None, soft_empty_cache=lambda: None)
    module('folder_paths', folder_names_and_paths={}, supported_pt_extensions=set())
    module('nodes',
           UNETLoader=lambda: SimpleNamespace(load_unet=lambda *args: ['model']),
           CLIPLoader=lambda: SimpleNamespace(load_clip=lambda *args: ['clip']),
           VAELoader=lambda: SimpleNamespace(load_vae=lambda *args: ['vae']),
           LoraLoaderModelOnly=lambda: SimpleNamespace(load_lora_model_only=lambda *args: ['accelerated-model']),
           CLIPTextEncode=lambda: SimpleNamespace(encode=lambda clip, prompt: [prompt]),
           VAEDecode=lambda: SimpleNamespace(decode=lambda *args: [np.zeros((5, 16, 16, 3))]),
           VAEDecodeTiled=lambda: SimpleNamespace(decode=decode_ltx))
    module('comfy_extras')
    module('comfy_extras.nodes_custom_sampler',
           BasicGuider=node(lambda *args: ['guider']), CFGGuider=node(lambda *args: ['guider']),
           RandomNoise=node(lambda *args: ['noise']), KSamplerSelect=node(lambda *args: ['sampler']),
           BasicScheduler=node(lambda *args: ['sigmas']), ManualSigmas=node(lambda *args: ['sigmas']),
           SamplerCustomAdvanced=node(lambda *args: ['draft', 'sampled']))
    module('comfy_extras.nodes_minimax_h3', MiniMaxH3ImageToVideo=node(h3_condition))
    module('comfy_extras.nodes_video', CreateVideo=node(create_video))
    module('comfy_extras.nodes_audio', VAEDecodeAudio=node(decode_audio))
    module('comfy_extras.nodes_lt',
           EmptyLTXVLatentVideo=node(ltx_video),
           LTXVConditioning=node(ltx_condition),
           LTXVConcatAVLatent=node(lambda *args: ['joint-av']),
           LTXVSeparateAVLatent=node(lambda *args: SimpleNamespace(result=('video', 'audio'))),
           LTXVDualCFGGuider=node(lambda *args: ['guider']))
    module('comfy_extras.nodes_lt_audio',
           LTXVEmptyLatentAudio=node(ltx_audio), LTXVAudioVAEDecode=node(decode_audio))
    module('comfy_extras.nodes_lt_upsampler', LTXVLatentUpsampler=node(lambda *args: ['upscaled']))
    module('comfy_extras.nodes_hunyuan', LatentUpscaleModelLoader=node(lambda *args: ['upscaler']))
    return calls


@pytest.mark.parametrize('generate_audio,legacy', [(True, False), (False, False), (True, True)])
def test_h3_worker_forwards_last_frame_and_audio_choice(tmp_path, monkeypatch, native_modules, generate_audio, legacy):
    calls = native_modules
    first = tmp_path/'first.png'
    last = tmp_path/'last.png'
    Image.new('RGB', (16, 16), 'red').save(first)
    Image.new('RGB', (16, 16), 'blue').save(last)
    payload = VideoGeneration(prompt='A moving wave', duration=15, generate_audio=generate_audio,
                              asset_id='a'*32, last_frame_id='b'*32).model_dump()
    if legacy:
        payload.pop('fps')
        payload.pop('generate_audio')
    status_path = tmp_path/'status.json'
    request = {'runtime': str(tmp_path), 'payload': payload,
               'files': ['model', 'encoder', 'video-vae', 'audio-vae', 'lora'],
               'model_roots': {}, 'input_path': str(first), 'last_frame_path': str(last),
               'status_path': str(status_path), 'output_path': str(tmp_path/'output.mp4')}
    config = tmp_path/'request.json'
    config.write_text(json.dumps(request), encoding='utf-8')
    monkeypatch.setattr(sys, 'argv', ['native_models_worker.py', '--request', str(config)])
    monkeypatch.setattr(sys, 'path', list(sys.path))
    for name in ('HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE', 'HF_HUB_DISABLE_TELEMETRY'):
        monkeypatch.setenv(name, '1')
    runpy.run_path(str(ROOT/'scripts/native_models_worker.py'), run_name='__main__')
    assert calls['h3']['length'] == 360  # The real H3 node then snaps to 362 frames.
    assert np.allclose(calls['h3']['first_frame'][0, 0, 0], [1, 0, 0])
    assert np.allclose(calls['h3']['last_frame'][0, 0, 0], [0, 0, 1])
    assert calls['encoded_fps'] == 24
    assert calls['encoded_audio'] == ('soundtrack' if generate_audio else None)
    assert calls.get('audio_decodes', 0) == int(generate_audio)
    final = json.loads(status_path.read_text(encoding='utf-8'))
    assert final['done'] and final['fps'] == 24 and final['generate_audio'] == generate_audio


@pytest.mark.parametrize('fps,generate_audio,legacy', [(25, True, False), (25, False, False), (24, True, True)])
def test_ltx_worker_keeps_frame_rate_and_audio_synchronized(tmp_path, native_modules, fps, generate_audio, legacy):
    calls = native_modules
    spec = importlib.util.spec_from_file_location('video_settings_ltx', ROOT/'scripts/native_ltx.py')
    worker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(worker)
    payload = VideoGeneration(model='ltx25', prompt='A moving wave', duration=20, fps=fps,
                              generate_audio=generate_audio).model_dump()
    if legacy:
        payload.pop('fps')
        payload.pop('generate_audio')
    request = {'payload': payload, 'files': ['model', 'encoder', 'video-vae', 'audio-vae', 'upscaler'],
               'output_path': str(tmp_path/'output.mp4')}
    statuses = []
    worker.generate_video(request, lambda *args, **kwargs: statuses.append(kwargs), ['Starting'])
    assert calls['latent_frames'] == calls['audio_frames'] == {24: 481, 25: 497}[fps]
    assert calls['conditioning_fps'] == calls['audio_fps'] == calls['encoded_fps'] == fps
    assert calls['encoded_audio'] == ('soundtrack' if generate_audio else None)
    assert calls.get('audio_decodes', 0) == int(generate_audio)
    assert statuses[-1]['done'] and statuses[-1]['fps'] == fps
    assert statuses[-1]['generate_audio'] == generate_audio


def test_video_api_keeps_settings_and_checks_both_reference_frames(client, monkeypatch):
    from app import main
    from test_studio import upload

    first, last = upload(client, 'red'), upload(client, 'blue')
    queued = []
    def submit(payload, kind):
        queued.append((payload, kind))
        return {'id': 'c'*32, 'payload': payload, 'type': kind}
    monkeypatch.setattr(main.runtime, 'submit', submit)
    assert client.get('/api/v1/health').json()['video_settings_version'] == 1
    values = {'prompt': 'An ocean wave', 'duration': 15, 'fps': 24, 'generate_audio': False,
              'asset_id': first['id'], 'last_frame_id': last['id']}
    response = client.post('/api/v1/videos', json=values)
    assert response.status_code == 202
    assert queued[-1][1] == 'video'
    assert all(queued[-1][0][key] == value for key, value in values.items())
    assert client.post('/api/v1/videos', json={**values, 'last_frame_id': 'f'*32}).status_code == 404
    main.store.update('assets', last['id'], trashed_at='test')
    assert client.post('/api/v1/videos', json=values).status_code == 422
    main.store.update('assets', last['id'], trashed_at=None)
    main.store.update('assets', first['id'], trashed_at='test')
    assert client.post('/api/v1/videos', json=values).status_code == 422
    main.store.update('assets', first['id'], trashed_at=None)
    response = client.post('/api/v1/videos', json={'model': 'ltx25', 'prompt': 'A wave',
                                                'duration': 20, 'fps': 25, 'generate_audio': False})
    assert response.status_code == 202
    assert queued[-1][0]['duration'] == 20 and queued[-1][0]['fps'] == 25
    assert len(queued) == 2


@pytest.mark.parametrize('model,fps,frames,audio', [('h3', 24, 362, False), ('ltx25', 25, 497, True)])
def test_native_adapter_preserves_reference_paths_and_actual_video_metadata(tmp_path, monkeypatch, model, fps, frames, audio):
    from app import native_adapter as adapter

    native = tmp_path/'native'
    interpreter = native/'venv/Scripts/python.exe'
    interpreter.parent.mkdir(parents=True)
    interpreter.touch()
    for name in ('logs', 'assets'):
        (tmp_path/name).mkdir()
    first = tmp_path/'first.png'
    last = tmp_path/'last.png'
    first.write_bytes(b'first-frame')
    last.write_bytes(b'last-frame')
    monkeypatch.setattr(adapter, 'DATA', tmp_path)
    monkeypatch.setattr(adapter, 'NATIVE_RUNTIME', native)
    monkeypatch.setattr(adapter, 'NATIVE_MODELS', tmp_path/'models')
    monkeypatch.setattr(adapter, 'CATALOG', {model: {'name': 'Test video', 'task': 'video', 'artifacts': []}})
    monkeypatch.setattr(adapter, 'asset_path', lambda store, id: first if id == 'a'*32 else last)
    requests = []
    class Process:
        returncode = 0
        def __init__(self, command, **kwargs):
            request = json.loads(Path(command[-1]).read_text(encoding='utf-8'))
            requests.append(request)
            Path(request['output_path']).write_bytes(b'video-output')
            Path(request['status_path']).write_text(json.dumps({'done': True, 'width': 768, 'height': 512,
                'frames': frames, 'fps': fps, 'generate_audio': audio}), encoding='utf-8')
        def poll(self):
            return 0
    monkeypatch.setattr(adapter.subprocess, 'Popen', Process)
    records = {}
    class Store:
        def put(self, kind, record):
            records[kind, record['id']] = record
        def update(self, kind, id, **values):
            records[kind, id] = values
    runtime = SimpleNamespace(store=Store(), unload=lambda: None, check=lambda id: None)
    payload = VideoGeneration(model=model, prompt='A wave', duration=15 if model == 'h3' else 20,
        fps=fps, generate_audio=audio, asset_id='a'*32 if model == 'h3' else None,
        last_frame_id='b'*32 if model == 'h3' else None).model_dump()
    result = adapter.run_native(runtime, 'c'*32, payload)
    if model == 'h3':
        assert requests[0]['input_path'] == str(first)
        assert requests[0]['last_frame_path'] == str(last)
    else:
        assert 'input_path' not in requests[0] and 'last_frame_path' not in requests[0]
    actual = records['videos', 'c'*32]
    assert actual['fps'] == result['fps'] == fps
    assert actual['frames'] == result['frames'] == frames
    assert actual['duration'] == result['duration'] == round(frames/fps, 3)
    assert actual['generate_audio'] == result['generate_audio'] == audio
    assert (tmp_path/'assets'/('c'*32+'.mp4')).read_bytes() == b'video-output'
