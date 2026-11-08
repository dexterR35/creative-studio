"""Provider selection and native-process failures stay deterministic and offline."""
import builtins
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

import httpx
import pytest

from app import prompts


CAPTION = 'Full-color photograph of a lighthouse on a rocky cliff, illuminated by lightning above stormy waves.'


@pytest.fixture
def providers(tmp_path, monkeypatch):
    runtime = tmp_path/'runtime'
    for relative in ('venv/Scripts/python.exe', 'comfy_extras/nodes_textgen.py', 'comfy/text_encoders/qwen35.py'):
        marker = runtime/relative
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text('installed', encoding='utf-8')
    models = tmp_path/'models'
    models.mkdir()
    model, system = models/'official.safetensors', models/'system_prompts.json'
    model.write_bytes(b'verified-local-model')
    system.write_text(json.dumps({'t2i': 'Official image caption instructions'}), encoding='utf-8')
    spec = {'artifacts': [{'path': 'text_encoders/official.safetensors', 'size': model.stat().st_size},
                          {'path': 'system_prompts.json', 'size': system.stat().st_size}]}
    located = {'text_encoders/official.safetensors': model, 'system_prompts.json': system}
    monkeypatch.setattr(prompts, 'CATALOG', {prompts.OFFICIAL_ID: spec})
    monkeypatch.setattr(prompts, 'locate', lambda item: located.get(item['path']))
    monkeypatch.setattr(prompts, 'NATIVE_RUNTIME', runtime)
    monkeypatch.setattr(prompts, 'DATA', tmp_path/'studio-data')
    def forbid_http(*args, **kwargs):
        pytest.fail('Prompt expansion must never contact an external text-model server')
    monkeypatch.setattr(httpx, 'get', forbid_http)
    monkeypatch.setattr(httpx, 'post', forbid_http)
    monkeypatch.setenv('AICS_PROMPT_PROVIDER', 'auto')
    monkeypatch.setenv('AICS_FLUX_PUP_ENGINE', 'auto')
    return SimpleNamespace(runtime=runtime, model=model, system=system, located=located)


@pytest.fixture
def hf_provider(providers):
    native_transformers = providers.runtime/'venv/Lib/site-packages/transformers/models/qwen3_5/modeling_qwen3_5.py'
    native_transformers.parent.mkdir(parents=True, exist_ok=True)
    native_transformers.write_text('installed', encoding='utf-8')
    for package in ('bitsandbytes', 'accelerate'):
        marker = prompts.DATA/'runtimes/flux-pup-python'/package/'__init__.py'
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text('installed', encoding='utf-8')
    metadata = providers.model.parent/'hf'
    metadata.mkdir()
    spec = prompts.CATALOG[prompts.OFFICIAL_ID]
    for name in ('config.json', 'generation_config.json', 'tokenizer.json', 'tokenizer_config.json',
                 'chat_template.jinja', 'preprocessor_config.json', 'processor_config.json',
                 'video_preprocessor_config.json'):
        path = metadata/name
        path.write_text('{}', encoding='utf-8')
        artifact = {'path': 'prompt_upsamplers/flux3/hf/'+name, 'size': path.stat().st_size}
        spec['artifacts'].append(artifact)
        providers.located[artifact['path']] = path
    providers.metadata = metadata
    return providers


def test_auto_uses_transformers_nf4_for_bf16_when_local_runtime_is_ready(hf_provider):
    selected = prompts.status()
    assert selected['provider'] == 'flux3' and selected['available']
    assert selected['official']['engine'] == 'transformers'
    assert selected['official']['precision'] == 'NF4 / BF16 compute'


def test_explicit_comfy_engine_keeps_bf16_route_even_when_nf4_is_ready(hf_provider, monkeypatch):
    monkeypatch.setenv('AICS_FLUX_PUP_ENGINE', 'comfy')
    selected = prompts.status()
    assert selected['official']['engine'] == 'comfy'
    assert selected['official']['precision'] == 'BF16 / CPU offload'


def test_auto_keeps_official_quantized_comfy_route_ahead_of_hf(hf_provider):
    item = prompts.QUANTIZED_MODELS[0][1]
    hf_provider.located[item['path']] = hf_provider.model.parent/Path(item['path']).name
    info, model, _ = prompts.official_info()
    assert info['engine'] == 'comfy' and info['precision'] == 'W4A8'
    assert model.name == Path(item['path']).name


def test_explicit_transformers_engine_uses_bf16_source_when_quant_is_also_present(hf_provider, monkeypatch):
    item = prompts.QUANTIZED_MODELS[0][1]
    hf_provider.located[item['path']] = hf_provider.model.parent/Path(item['path']).name
    monkeypatch.setenv('AICS_FLUX_PUP_ENGINE', 'transformers')
    info, model, _ = prompts.official_info()
    assert info['engine'] == 'transformers' and info['precision'] == 'NF4 / BF16 compute'
    assert model == hf_provider.model


def test_auto_can_use_hf_when_a_quant_exists_but_comfy_nodes_are_missing(hf_provider):
    item = prompts.QUANTIZED_MODELS[0][1]
    hf_provider.located[item['path']] = hf_provider.model.parent/Path(item['path']).name
    (hf_provider.runtime/'comfy_extras/nodes_textgen.py').unlink()
    info, model, _ = prompts.official_info()
    assert info['engine'] == 'transformers' and info['precision'] == 'NF4 / BF16 compute'
    assert model == hf_provider.model


@pytest.mark.parametrize('missing', ['bitsandbytes', 'accelerate', 'metadata', 'transformers'])
def test_forced_hf_engine_requires_all_runtime_and_tokenizer_files(hf_provider, monkeypatch, missing):
    if missing in {'bitsandbytes', 'accelerate'}:
        (prompts.DATA/'runtimes/flux-pup-python'/missing/'__init__.py').unlink()
    elif missing == 'transformers':
        (hf_provider.runtime/'venv/Lib/site-packages/transformers/models/qwen3_5/modeling_qwen3_5.py').unlink()
    else:
        hf_provider.located.pop('prompt_upsamplers/flux3/hf/tokenizer.json')
    monkeypatch.setenv('AICS_FLUX_PUP_ENGINE', 'transformers')
    selected = prompts.status()
    assert selected['provider'] is None and not selected['available']
    assert not selected['official']['runtime_available'] and 'runtime' in selected['message']
    with pytest.raises(ValueError, match='unavailable'):
        prompts.expand('A lighthouse')


def test_invalid_official_engine_configuration_is_rejected(providers, monkeypatch):
    monkeypatch.setenv('AICS_FLUX_PUP_ENGINE', 'unsupported')
    with pytest.raises(ValueError, match='AICS_FLUX_PUP_ENGINE'):
        prompts.status()


def test_installed_official_model_is_the_only_provider_without_http_calls(providers):
    selected = prompts.status()
    assert selected['available'] and selected['provider'] == 'flux3'
    assert selected['model'] == prompts.OFFICIAL_REPO
    assert selected['official']['precision'] == 'BF16 / CPU offload'
    assert selected['official']['missing_bytes'] == 0
    assert selected['official_only'] is True and selected['message'] is None


def test_smaller_official_quants_are_preferred_when_available(providers):
    for precision, artifact in prompts.QUANTIZED_MODELS:
        providers.located[artifact['path']] = providers.model.parent/Path(artifact['path']).name
    assert prompts.official_info()[0]['precision'] == 'W4A8'
    providers.located.pop(prompts.QUANTIZED_MODELS[0][1]['path'])
    assert prompts.official_info()[0]['precision'] == 'INT8'


@pytest.mark.parametrize('missing', ['model', 'system', 'runtime'])
def test_missing_official_components_disable_expansion_without_a_fallback(providers, missing):
    if missing == 'runtime':
        (providers.runtime/'comfy_extras/nodes_textgen.py').unlink()
    else:
        providers.located.pop('system_prompts.json' if missing == 'system' else 'text_encoders/official.safetensors')
    selected = prompts.status()
    assert not selected['available'] and selected['provider'] is None
    assert selected['official_only'] is True
    assert ('runtime' if missing == 'runtime' else 'not installed') in selected['message']
    with pytest.raises(ValueError, match='unavailable'):
        prompts.expand('A lighthouse')


def test_forced_official_mode_does_not_substitute_ollama_when_missing(providers, monkeypatch):
    providers.located.clear()
    monkeypatch.setenv('AICS_PROMPT_PROVIDER', 'flux3')
    selected = prompts.status()
    assert not selected['available'] and selected['provider'] is None
    with pytest.raises(ValueError, match='unavailable'):
        prompts.expand('A lighthouse')


@pytest.mark.parametrize('legacy_preference', ['auto', 'flux3', 'ollama', 'unknown-engine'])
def test_obsolete_provider_setting_cannot_select_a_different_model(providers, monkeypatch, legacy_preference):
    monkeypatch.setenv('AICS_PROMPT_PROVIDER', legacy_preference)
    selected = prompts.status()
    assert selected['provider'] == 'flux3' and selected['official_only']
    providers.located.clear()
    assert prompts.status()['available'] is False


def test_status_never_imports_native_gpu_libraries(providers, monkeypatch):
    original = builtins.__import__
    def guarded(name, *args, **kwargs):
        assert not (name == 'torch' or name.startswith(('torch.', 'comfy.', 'comfy_extras.')))
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, '__import__', guarded)
    assert prompts.status()['provider'] == 'flux3'


def test_expected_provider_mismatch_stops_before_starting_inference(providers, monkeypatch):
    monkeypatch.setattr(prompts, '_official_expand', lambda *args: pytest.fail('Provider changed before inference'))
    with pytest.raises(ValueError, match='expander changed'):
        prompts.expand('A lighthouse', expected_provider='ollama')


def test_official_failure_is_reported_without_silent_ollama_substitution(providers, monkeypatch):
    def fail(*args):
        raise ValueError('Native upsampler failed')
    monkeypatch.setattr(prompts, '_official_expand', fail)
    with pytest.raises(ValueError, match='Native upsampler failed'):
        prompts.expand('A lighthouse', expected_provider='flux3')


def fake_process(monkeypatch, result, *, returncode=0):
    captured = {}
    class Process:
        pid = 12345
        def __init__(self):
            self.returncode = None
        def wait(self, timeout):
            self.returncode = returncode
            return returncode
        def poll(self):
            return self.returncode
    def launch(args, **kwargs):
        request_path = Path(args[-1])
        request = json.loads(request_path.read_text(encoding='utf-8'))
        captured.update(request=request, options=kwargs, work=request_path.parent, command=args)
        if result is not None:
            Path(request['output_path']).write_text(json.dumps(result), encoding='utf-8')
        return Process()
    monkeypatch.setattr(prompts.subprocess, 'Popen', launch)
    return captured


def test_native_result_is_validated_and_process_request_uses_verified_paths(providers, monkeypatch):
    captured = fake_process(monkeypatch, {'prompt': '<think>planning</think>\n"'+CAPTION+'"', 'peak_vram_mb': 123})
    result = prompts.expand(' A lighthouse ', 1344, 768, expected_provider='flux3')
    assert result['prompt'] == CAPTION and result['provider'] == 'flux3'
    assert result['peak_vram_mb'] == 123
    request = captured['request']
    assert request['prompt'] == 'TARGET CANVAS: 7:4\nA lighthouse'
    assert request['model_path'] == str(providers.model.resolve())
    assert request['system_prompt'] == 'Official image caption instructions'
    assert captured['options']['env']['HF_HUB_OFFLINE'] == '1'
    assert captured['options']['env']['TRANSFORMERS_OFFLINE'] == '1'
    assert not captured['work'].exists()


def test_hf_subprocess_receives_local_metadata_and_isolated_packages(hf_provider, monkeypatch):
    captured = fake_process(monkeypatch, {'prompt': CAPTION, 'tokens': 20, 'peak_vram_mb': 6000})
    result = prompts.expand('A lighthouse', expected_provider='flux3')
    assert result['engine'] == 'transformers' and result['provider'] == 'flux3'
    assert result['output_tokens'] == 20 and result['input_tokens'] is None
    assert Path(captured['command'][2]).name == 'flux_prompt_transformers_worker.py'
    assert captured['request']['metadata_path'] == str(hf_provider.metadata)
    assert captured['request']['python_packages_path'] == str(prompts.DATA/'runtimes/flux-pup-python')
    assert captured['request']['model_path'] == str(hf_provider.model.resolve())
    assert not captured['work'].exists()


def test_comfy_subprocess_does_not_receive_hf_runtime_paths(hf_provider, monkeypatch):
    monkeypatch.setenv('AICS_FLUX_PUP_ENGINE', 'comfy')
    captured = fake_process(monkeypatch, {'prompt': CAPTION})
    assert prompts.expand('A lighthouse')['engine'] == 'comfy'
    assert Path(captured['command'][2]).name == 'flux_prompt_worker.py'
    assert 'metadata_path' not in captured['request'] and 'python_packages_path' not in captured['request']


@pytest.mark.parametrize('result', [[], {'prompt': None}, {'prompt': 42}, {'prompt': 'Too short'},
                                   {'prompt': 'word '*801}, {'prompt': '<think>Only hidden reasoning</think>'}])
def test_invalid_native_output_cannot_become_a_generation_prompt(providers, monkeypatch, result):
    captured = fake_process(monkeypatch, result)
    with pytest.raises(ValueError):
        prompts.expand('A lighthouse')
    assert not captured['work'].exists()


@pytest.mark.parametrize('result,returncode', [(None, 0), ({'prompt': CAPTION}, 1)])
def test_missing_result_or_failed_native_process_is_reported(providers, monkeypatch, result, returncode):
    fake_process(monkeypatch, result, returncode=returncode)
    with pytest.raises(ValueError, match='invalid result|expansion failed'):
        prompts.expand('A lighthouse')


@pytest.mark.parametrize('contents', ['not-json', '{}', '{"t2i": null}', '{"t2i": "  "}'])
def test_invalid_official_system_instructions_stop_before_process_launch(providers, monkeypatch, contents):
    providers.system.write_text(contents, encoding='utf-8')
    monkeypatch.setattr(prompts.subprocess, 'Popen', lambda *args, **kwargs: pytest.fail('Do not run with invalid instructions'))
    with pytest.raises(ValueError, match='instructions'):
        prompts.expand('A lighthouse')


def test_native_launch_error_retains_a_log_but_cleans_temporary_requests(providers, monkeypatch):
    def fail(*args, **kwargs):
        raise OSError('Could not launch native Python')
    monkeypatch.setattr(prompts.subprocess, 'Popen', fail)
    with pytest.raises(ValueError, match='could not start'):
        prompts.expand('A lighthouse')
    assert not list((prompts.DATA/'temp').iterdir())
    assert len(list((prompts.DATA/'logs').glob('prompt-upsampler-*.log'))) == 1


def test_timeout_stops_native_python_and_stubborn_child_before_cleaning_work(providers, monkeypatch):
    events = []
    class Child:
        def __init__(self, name):
            self.name = name
        def terminate(self):
            events.append(self.name+' terminate')
        def kill(self):
            events.append(self.name+' kill')
    normal, stubborn = Child('normal'), Child('stubborn')
    class Process:
        pid = 45678
        returncode = None
        def wait(self, timeout):
            events.append(('parent wait', timeout))
            if timeout in {prompts.OFFICIAL_TIMEOUT, 10}:
                raise subprocess.TimeoutExpired('native prompt worker', timeout)
            self.returncode = -9
            return -9
        def poll(self):
            return self.returncode
        def terminate(self):
            events.append('parent terminate')
        def kill(self):
            events.append('parent kill')
    process = Process()
    monkeypatch.setattr(prompts.subprocess, 'Popen', lambda *args, **kwargs: process)
    monkeypatch.setattr(prompts.psutil, 'Process', lambda pid: SimpleNamespace(children=lambda recursive: [normal, stubborn]))
    def wait_children(children, timeout):
        events.append(('children wait', len(children)))
        return ([normal], [stubborn]) if len(children) == 2 else ([stubborn], [])
    monkeypatch.setattr(prompts.psutil, 'wait_procs', wait_children)
    with pytest.raises(ValueError, match='timed out'):
        prompts.expand('A lighthouse')
    assert 'normal terminate' in events and 'stubborn terminate' in events
    assert 'parent terminate' in events and 'parent kill' in events and 'stubborn kill' in events
    assert events.index('stubborn kill') < events.index(('children wait', 1))
    assert not list((prompts.DATA/'temp').iterdir())
