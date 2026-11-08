"""Exercise dedicated upsampler orchestration without native inference or downloads."""
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest


SCRIPT = Path(__file__).resolve().parents[2]/'scripts/flux_prompt_worker.py'


@pytest.fixture
def worker():
    spec = importlib.util.spec_from_file_location('tested_flux_prompt_worker', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def native(monkeypatch, tmp_path):
    calls = {}

    def module(name, **attributes):
        value = ModuleType(name)
        value.__path__ = []
        value.__dict__.update(attributes)
        monkeypatch.setitem(sys.modules, name, value)
        parent, _, child = name.rpartition('.')
        if parent in sys.modules:
            monkeypatch.setattr(sys.modules[parent], child, value, raising=False)
        return value

    def load_clip(*args, **kwargs):
        calls['load_clip'] = (args, kwargs)
        return ['dedicated-model']

    def generate(*args, **kwargs):
        calls['generate'] = (args, kwargs)
        if calls.get('error'):
            raise RuntimeError(calls['error'])
        return SimpleNamespace(result=(calls.get('caption', '  Full-color photograph of a lighthouse.  '), ''))

    module('comfy')
    module('comfy.options', enable_args_parsing=lambda: calls.update(argv=list(sys.argv)))
    module('torch', set_grad_enabled=lambda value: calls.update(grad=value),
           cuda=SimpleNamespace(is_available=lambda: calls.get('cuda', True),
                                reset_peak_memory_stats=lambda: calls.update(reset_peak=True),
                                max_memory_allocated=lambda: 7*1024**2))
    folders = module('folder_paths', folder_names_and_paths={'text_encoders': (['other-model-folder'], set())},
                     supported_pt_extensions={'.safetensors'})
    module('nodes', CLIPLoader=lambda: SimpleNamespace(load_clip=load_clip))
    module('comfy_extras')
    module('comfy_extras.nodes_textgen', TextGenerate=SimpleNamespace(execute=generate))
    monkeypatch.setattr(sys, 'path', list(sys.path))
    monkeypatch.setattr(sys, 'argv', list(sys.argv))
    for name in ('HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE', 'HF_HUB_DISABLE_TELEMETRY'):
        monkeypatch.setenv(name, '0')  # Register restoration before worker sets offline flags.
    runtime = tmp_path/'runtime'
    (runtime/'comfy').mkdir(parents=True)
    model = tmp_path/'verified-models'/'official.safetensors'
    model.parent.mkdir()
    model.write_bytes(b'verified-by-caller')
    request = {'runtime': str(runtime), 'model_path': str(model),
               'prompt': 'TARGET CANVAS: 1344:768\nA lighthouse in a storm',
               'system_prompt': 'Official BFL instructions supplied by the caller',
               'output_path': str(tmp_path/'caption.json')}
    return calls, folders, request


def test_official_upsampler_uses_native_offload_and_template_parameters(worker, native):
    calls, folders, request = native
    result = worker.expand(request)
    assert calls['load_clip'] == (('official.safetensors', 'flux3'), {'device': 'default'})
    assert folders.folder_names_and_paths['text_encoders'][0] == [str(Path(request['model_path']).parent)]
    args, kwargs = calls['generate']
    assert args[:3] == ('dedicated-model', request['prompt'], 3584)
    assert args[3] == {'sampling_mode': 'on', 'temperature': 1.0, 'top_k': 1, 'top_p': .95,
                       'min_p': 0., 'repetition_penalty': 1., 'seed': 0, 'presence_penalty': 1.5}
    assert kwargs == {'thinking': False, 'use_default_template': True, 'mtp': 'off',
                      'system_prompt': request['system_prompt']}
    assert '--disable-all-custom-nodes' in calls['argv'] and '--disable-partner-nodes' in calls['argv']
    assert '--lowvram' not in calls['argv'] and '--gpu-only' not in calls['argv'] and '--cpu' not in calls['argv']
    assert calls['grad'] is False and calls['reset_peak']
    assert result == {'prompt': 'Full-color photograph of a lighthouse.', 'peak_vram_mb': 7}
    assert json.loads(Path(request['output_path']).read_text(encoding='utf-8')) == result
    assert not Path(request['output_path']).with_suffix('.tmp').exists()


def test_cpu_runtime_reports_zero_gpu_memory(worker, native):
    calls, _, request = native
    calls['cuda'] = False
    assert worker.expand(request)['peak_vram_mb'] == 0
    assert 'reset_peak' not in calls


@pytest.mark.parametrize('caption', ['', ' \n\t '])
def test_empty_caption_fails_without_success_file(worker, native, caption):
    calls, _, request = native
    calls['caption'] = caption
    with pytest.raises(RuntimeError, match='empty caption'):
        worker.expand(request)
    assert not Path(request['output_path']).exists()


def test_native_failure_exits_nonzero_and_records_traceback(worker, native, monkeypatch, tmp_path, capsys):
    calls, _, request = native
    calls['error'] = 'inference failed'
    config = tmp_path/'request.json'
    config.write_text(json.dumps(request), encoding='utf-8')
    monkeypatch.setattr(sys, 'argv', ['flux_prompt_worker.py', '--request', str(config)])
    assert worker.main() == 1
    assert 'RuntimeError: inference failed' in capsys.readouterr().err
    assert not Path(request['output_path']).exists()


def test_missing_local_weights_fail_before_native_loading(worker, native):
    calls, _, request = native
    Path(request['model_path']).unlink()
    with pytest.raises(FileNotFoundError):
        worker.expand(request)
    assert 'load_clip' not in calls
