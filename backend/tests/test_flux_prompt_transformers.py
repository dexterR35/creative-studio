import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import pytest


SCRIPT = Path(__file__).resolve().parents[2]/'scripts/flux_prompt_transformers_worker.py'


@pytest.fixture
def worker():
    spec = importlib.util.spec_from_file_location('tested_flux_prompt_transformers', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def native(worker, monkeypatch, tmp_path):
    calls = {}
    class FakeTensor:
        def __init__(self, values):
            self.values = values
            self.shape = (len(values), len(values[0])) if values and isinstance(values[0], list) else (len(values),)
        def __getitem__(self, key):
            row, columns = key
            return FakeTensor(self.values[row][columns])
    class Inputs(dict):
        def to(self, device):
            calls['input_device'] = device
            return self
    class Processor:
        def apply_chat_template(self, messages, **kwargs):
            calls['template'] = (messages, kwargs)
            return Inputs(input_ids=FakeTensor([[10, 11, 12]]))
        def decode(self, generated, **kwargs):
            calls['decoded'] = generated.values
            return calls.get('caption', '  Full-color photograph of a stormy lighthouse above crashing waves.  ')
    class Model:
        @property
        def hf_device_map(self):
            return calls.get('device_map', {'': 0})
        def eval(self):
            calls['eval'] = True
            return self
        def generate(self, **kwargs):
            calls['generation'] = kwargs
            if calls.get('error'):
                raise RuntimeError(calls['error'])
            return FakeTensor([[10, 11, 12, 20, 21, 22, 23]])
    def load(kind, value):
        def from_pretrained(path, **kwargs):
            calls[kind] = (path, kwargs)
            folder = Path(path)
            assert (folder/'model.safetensors').read_bytes() == b'verified-bf16-model'
            assert all((folder/name).is_file() for name in worker.METADATA_FILES)
            calls['work'] = folder
            return value
        return from_pretrained
    def quantization(**kwargs):
        calls['quantization'] = kwargs
        return 'nf4-config'
    class Inference:
        def __enter__(self):
            calls['inference_mode'] = True
        def __exit__(self, *args):
            pass
    torch = ModuleType('torch')
    torch.bfloat16 = 'bf16'
    torch.cuda = SimpleNamespace(
        is_available=lambda: calls.get('cuda', True),
        mem_get_info=lambda device: (calls.get('free_bytes', 16*1024**3), 16*1024**3),
        reset_peak_memory_stats=lambda: calls.update(reset_peak=True),
        max_memory_allocated=lambda: 6*1024**3,
        empty_cache=lambda: calls.update(cleaned=True),
    )
    torch.inference_mode = Inference
    transformers = ModuleType('transformers')
    transformers.AutoProcessor = SimpleNamespace(from_pretrained=load('processor', Processor()))
    transformers.Qwen3_5ForConditionalGeneration = SimpleNamespace(from_pretrained=load('model', Model()))
    transformers.BitsAndBytesConfig = quantization
    transformers.LogitsProcessor = type('LogitsProcessor', (), {})
    transformers.LogitsProcessorList = list
    monkeypatch.setitem(sys.modules, 'torch', torch)
    monkeypatch.setitem(sys.modules, 'transformers', transformers)
    monkeypatch.setattr(sys, 'path', list(sys.path))
    for name in ('HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE', 'HF_HUB_DISABLE_TELEMETRY'):
        monkeypatch.setenv(name, '0')
    model = tmp_path/'official.safetensors'
    model.write_bytes(b'verified-bf16-model')
    metadata = tmp_path/'metadata'
    metadata.mkdir()
    for name in worker.METADATA_FILES:
        (metadata/name).write_text('{}', encoding='utf-8')
    packages = tmp_path/'packages'
    packages.mkdir()
    request = {'runtime': str(tmp_path/'runtime'), 'model_path': str(model),
               'metadata_path': str(metadata), 'python_packages_path': str(packages),
               'system_prompt': 'Official BFL caption instructions', 'prompt': 'A lighthouse in a storm',
               'output_path': str(tmp_path/'caption.json')}
    return calls, request


def test_nf4_worker_uses_local_verified_model_and_greedy_official_prompting(worker, native):
    calls, request = native
    result = worker.expand(request)
    assert calls['quantization'] == {'load_in_4bit': True, 'bnb_4bit_quant_type': 'nf4',
                                     'bnb_4bit_use_double_quant': True, 'bnb_4bit_compute_dtype': 'bf16'}
    _, options = calls['model']
    assert options['local_files_only'] and options['trust_remote_code'] is False
    assert options['device_map'] == {'': 0} and options['max_memory'] == {0: 14*1024**3}
    assert options['attn_implementation'] == 'sdpa'
    assert calls['processor'][1] == {'local_files_only': True, 'trust_remote_code': False}
    messages, options = calls['template']
    assert messages == [{'role': 'system', 'content': request['system_prompt']},
                        {'role': 'user', 'content': request['prompt']}]
    assert options['enable_thinking'] is False and calls['input_device'] == 'cuda:0'
    assert calls['generation']['max_new_tokens'] == 3584
    assert calls['generation']['do_sample'] is False and calls['generation']['use_cache']
    assert 'presence_penalty' not in calls['generation']
    assert len(calls['generation']['logits_processor']) == 1
    assert calls['decoded'] == [20, 21, 22, 23]
    assert result['tokens'] == 4 and result['peak_vram_mb'] == 6144
    assert json.loads(Path(request['output_path']).read_text(encoding='utf-8')) == result
    assert calls['inference_mode'] and calls['eval'] and calls['cleaned']
    assert not calls['work'].exists()
    assert Path(request['model_path']).read_bytes() == b'verified-bf16-model'


def test_generated_presence_penalty_excludes_prompt_and_counts_repetition_once(worker):
    import torch
    processor = worker.presence_penalty_processor(object, prompt_length=3)
    input_ids = torch.tensor([[1, 2, 3, 4, 4, 5], [2, 3, 4, 2, 2, 2]])
    actual = processor(input_ids, torch.zeros(2, 7))
    expected = torch.tensor([[0., 0., 0., 0., -1.5, -1.5, 0.], [0., 0., -1.5, 0., 0., 0., 0.]])
    assert torch.equal(actual, expected)
    assert torch.equal(processor(input_ids[:, :3], torch.zeros(2, 7)), torch.zeros(2, 7))


@pytest.mark.parametrize('device_map', [{'': 'cpu'}, {'layer': 'cuda:0', 'other': 'disk'}])
def test_nf4_worker_rejects_silent_cpu_or_disk_offload(worker, native, device_map):
    calls, request = native
    calls['device_map'] = device_map
    with pytest.raises(RuntimeError, match='offloading are disabled'):
        worker.expand(request)
    assert 'generation' not in calls
    assert calls['cleaned'] and not calls['work'].exists()


@pytest.mark.parametrize('change', ['no-cuda', 'no-budget'])
def test_nf4_requires_gpu_and_free_memory_reserve_before_loading(worker, native, change):
    calls, request = native
    calls['cuda'] = change != 'no-cuda'
    calls['free_bytes'] = worker.RESERVE_BYTES
    with pytest.raises(ValueError, match='CUDA GPU|free GPU memory'):
        worker.expand(request)
    assert 'model' not in calls


def test_hardlink_failure_does_not_duplicate_checkpoint(worker, native, monkeypatch):
    calls, request = native
    def cannot_link(*args):
        raise OSError('Different filesystem')
    monkeypatch.setattr(worker.os, 'link', cannot_link)
    with pytest.raises(ValueError, match='without duplicating'):
        worker.expand(request)
    assert 'model' not in calls
    assert not list(Path(request['output_path']).parent.glob('flux-pup-hf-*'))
    assert Path(request['model_path']).read_bytes() == b'verified-bf16-model'


@pytest.mark.parametrize('failure', ['empty', 'inference'])
def test_nf4_generation_failure_removes_staging_links_and_does_not_write_success(worker, native, failure):
    calls, request = native
    calls['caption'] = '  '
    if failure == 'inference':
        calls['error'] = 'Inference failed'
    with pytest.raises(RuntimeError):
        worker.expand(request)
    assert calls['cleaned'] and not calls['work'].exists()
    assert not Path(request['output_path']).exists()
