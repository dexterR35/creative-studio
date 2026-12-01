import builtins
import json
import pytest
from app import prompts

CAPTION = 'A detailed photograph of a lighthouse beneath storm clouds beside the rough blue sea.'

@pytest.fixture
def provider(tmp_path, monkeypatch):
    system = tmp_path/'system.json'
    system.write_text(json.dumps({'t2i': 'Official image caption instructions'}))
    monkeypatch.setattr(prompts, 'official_info', lambda: ({'installed': True, 'runtime_available': True}, 'official.safetensors', system))
    return system

def test_expansion_submits_official_graph_and_persists_identity(provider, monkeypatch):
    sent, ids = {}, []
    def execute(graph, prompt_id, **kwargs):
        sent.update(graph)
        kwargs['submitted']()
        return {'outputs': {str(len(graph)): {'text': [CAPTION]}}}
    monkeypatch.setattr(prompts.comfy, 'execute', execute)
    result = prompts.expand(' A lighthouse ', 1344, 768, expected_provider='flux3', submitted=ids.append)
    assert result['prompt'] == CAPTION and result['engine'] == 'comfy'
    assert result['input_tokens'] is None and result['output_tokens'] is None
    assert len(ids) == 1
    nodes = {n['class_type']: n['inputs'] for n in sent.values()}
    assert nodes['CLIPLoader']['clip_name'] == 'official.safetensors'
    generation = nodes['TextGenerateV2']
    assert generation['prompt'] == 'TARGET CANVAS: 7:4\nA lighthouse'
    assert generation['system_prompt'] == 'Official image caption instructions'
    assert generation['sampling_mode.top_k'] == 1
    assert generation['sampling_mode.presence_penalty'] == 1.5
    assert not generation['thinking'] and generation['mtp'] == 'off'

@pytest.mark.parametrize('caption', [None, 42, '', 'Too short', 'word '*801, '<think>Hidden thoughts only</think>'])
def test_invalid_caption_is_rejected(caption):
    with pytest.raises(ValueError): prompts._caption(caption)

@pytest.mark.parametrize('contents', ['not-json', '{}', '{"t2i":null}', '{"t2i":" "}'])
def test_invalid_official_instructions_prevent_submission(provider, monkeypatch, contents):
    provider.write_text(contents)
    monkeypatch.setattr(prompts.comfy, 'execute', lambda *a, **kw: pytest.fail('Invalid instructions must not submit'))
    with pytest.raises(ValueError, match='instructions'): prompts.expand('A lighthouse')

def test_server_failure_has_no_alternate_engine(provider, monkeypatch):
    def fail(*a, **kw): raise ValueError('ComfyUI generation failed')
    monkeypatch.setattr(prompts.comfy, 'execute', fail)
    with pytest.raises(ValueError, match='ComfyUI generation failed'): prompts.expand('A lighthouse')

def test_status_requires_registered_model_system_and_nodes(monkeypatch, tmp_path):
    weights = prompts.PROMPT_WEIGHTS[0][0]
    system = tmp_path/'system.json'; system.write_text('{}')
    monkeypatch.setattr(prompts, 'locate', lambda item: system)
    info = {'CLIPLoader': {'input': {'required': {'clip_name': [[weights]]}}}, 'TextGenerateV2': {}, 'SaveText': {}}
    monkeypatch.setattr(prompts.comfy, 'information', lambda **kw: info)
    assert prompts.status()['available']
    del info['TextGenerateV2']
    assert not prompts.status()['available']

def test_provider_mismatch_prevents_submission(provider):
    with pytest.raises(ValueError, match='official FLUX 3'): prompts.expand('A lighthouse', expected_provider='ollama')
