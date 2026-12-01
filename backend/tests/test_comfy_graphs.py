import pytest
from app import comfy_graphs as graphs
from app.schemas import Generation, VideoGeneration


@pytest.fixture(autouse=True)
def visible_models(monkeypatch):
    monkeypatch.setattr(graphs.comfy, 'model_name', lambda category, filename: filename)


def by_kind(graph, kind):
    return [node['inputs'] for node in graph.values() if node['class_type'] == kind]


@pytest.mark.parametrize('model,prefix', [('qwen21', 'image_'), ('flux3-klein-base', 'image')])
def test_edit_references_keep_source_mask_then_reference_order(model, prefix):
    p = Generation(model=model, prompt='Change the finish').model_dump() | {'mask_id': 'mask'}
    graph, _ = graphs.image_graph(p, ['source.png', 'mask.png', 'reference.png'], 'job')
    loads = by_kind(graph, 'LoadImage')
    assert [n['image'] for n in loads] == ['source.png', 'mask.png', 'reference.png']
    kind = 'TextEncodeQwenImage21' if model == 'qwen21' else 'ReferenceMultiLatent'
    encoded = by_kind(graph, kind)[0]
    start = 1 if model == 'qwen21' else 0
    assert [encoded[f'images.{prefix}{n}'][0] for n in range(start, start+3)] == ['1', '2', '3']
    if model == 'qwen21':
        assert encoded['resolution'] == 0 and 'white regions' in encoded['prompt']


@pytest.mark.parametrize('audio', [True, False])
def test_h3_reference_frames_sound_and_turbo_schedule(audio):
    p = VideoGeneration(model='h3', prompt='Ocean waves', generate_audio=audio).model_dump()
    graph, _ = graphs.video_graph(p, {'first_frame': 'first.png', 'last_frame': 'last.png'}, 'job')
    conditioning = by_kind(graph, 'MiniMaxH3ImageToVideo')[0]
    assert conditioning['first_frame'] == ['1', 0] and conditioning['last_frame'] == ['2', 0]
    assert by_kind(graph, 'BasicScheduler')[0]['steps'] == 8
    assert ('audio' in by_kind(graph, 'CreateVideo')[0]) == audio


@pytest.mark.parametrize('start,audio', [(None, True), ('source.png', False)])
def test_fasth3_reuses_the_installed_workflow(monkeypatch, start, audio):
    def request(method, path, *, json):
        assert (method, path) == ('POST', '/camera-studio/animation/api/graph')
        assert json['engine'] == 'fasth3' and json['seed'] == 42
        assert json['h3_input'] == ('image' if start else 'text') and json['image'] == start
        return type('Response', (), {'json': lambda _: {'prompt': {'60': {
            'class_type': 'VHS_VideoCombine', 'inputs': {'audio': ['44', 0], 'filename_prefix': 'old'},
        }}}})()

    monkeypatch.setattr(graphs.comfy, 'request', request)
    p = VideoGeneration(model='fasth3', prompt='Ocean waves', seed=42, generate_audio=audio).model_dump()
    graph, output = graphs.video_graph(p, {'first_frame': start} if start else {}, 'job')
    assert output == '60'
    assert graph[output]['inputs']['filename_prefix'] == 'Creative_Studio/job'
    assert ('audio' in graph[output]['inputs']) == audio


@pytest.mark.parametrize('start', [None, 'source.png'])
def test_wan_5b_generates_silent_video_with_optional_start_image(start):
    p = VideoGeneration(model='wan22-5b', prompt='Ocean waves', duration=5).model_dump()
    graph, _ = graphs.video_graph(p, {'first_frame': start} if start else {}, 'job')
    latent = by_kind(graph, 'Wan22ImageToVideoLatent')[0]
    assert latent['length'] == 121
    assert ('start_image' in latent) == bool(start)
    assert by_kind(graph, 'CLIPLoader')[0]['type'] == 'wan'
    assert 'audio' not in by_kind(graph, 'CreateVideo')[0] and not p['generate_audio']


@pytest.mark.parametrize('model', ['fasth3', 'wan22-5b'])
def test_new_video_models_reject_end_frames(model):
    with pytest.raises(ValueError, match='start image only'):
        VideoGeneration(model=model, prompt='Ocean waves', last_frame_id='a'*32)


@pytest.mark.parametrize('start_image,steps,audio', [(False, 4, True), (True, 8, False), (False, 16, False)])
def test_ltx_turbo_uses_merged_model_one_pass_and_requested_controls(start_image, steps, audio):
    p = VideoGeneration(model='ltx25-uncensored', prompt='[VISUAL] Ocean waves', width=512, height=512, steps=steps,
                        guidance=3, negative_prompt='blur', generate_audio=audio, asset_id='a'*32 if start_image else None).model_dump()
    graph, _ = graphs.video_graph(p, {'first_frame': 'image.png'} if start_image else {}, 'job')
    sampler = by_kind(graph, 'KSampler')[0]
    assert (sampler['steps'], sampler['cfg'], sampler['sampler_name'], sampler['scheduler']) == (steps, 3, 'euler', 'simple')
    assert len(by_kind(graph, 'KSampler')) == 1 and not by_kind(graph, 'LoraLoaderModelOnly')
    assert bool(by_kind(graph, 'LTXVImgToVideoInplace')) == start_image
    assert by_kind(graph, 'EmptyLTXVLatentVideo')[0]['width'] == 512
    assert ('audio' in by_kind(graph, 'CreateVideo')[0]) == audio
    assert by_kind(graph, 'CLIPLoader')[0]['type'] == 'ltxv'
    assert 'blur' in [node['text'] for node in by_kind(graph, 'CLIPTextEncode')]


@pytest.mark.parametrize('duration', [.2, 1, 1.3, 3.7, 5])
def test_stock_ltx_keeps_two_stage_schedule_and_aligned_frames(duration):
    p = VideoGeneration(model='ltx25', prompt='Ocean waves', duration=duration).model_dump()
    graph, _ = graphs.video_graph(p, {}, 'job')
    assert (by_kind(graph, 'EmptyLTXVLatentVideo')[0]['length'] - 1) % 8 == 0
    assert len(by_kind(graph, 'SamplerCustomAdvanced')) == 2
    assert len(by_kind(graph, 'LTXVLatentUpsampler')) == 1


def test_ltx_turbo_installation_is_pinned_and_uses_publisher_filenames():
    from app.model_catalog import CATALOG
    files = CATALOG['ltx25-uncensored']['artifacts']
    assert len(files) == 4
    assert sum(item['size'] for item in files) == 36468259016
    for item in files:
        assert item['repository'] == 'frtertaer/LTX-2.5-uncensored-v1.1-FP8'
        assert len(item['revision']) == 40 and len(item['sha256']) == 64
        assert item['remote_path'] == 'split/' + item['path']


def test_turbo_start_frame_requires_eight_steps():
    with pytest.raises(ValueError, match='at least 8 steps'):
        VideoGeneration(model='ltx25-uncensored', prompt='Ocean waves', asset_id='a'*32, steps=4)


def test_standalone_chrome_keeps_controller_ids_hidden():
    from app.workbenches import WorkspaceHTML
    parser = WorkspaceHTML()
    parser.feed('<header class="topbar"><span id="connection">Ready</span></header><main id="workbench">Controls</main>')
    result = ''.join(parser.parts)
    assert 'id="connection"' in result and 'display:none!important' in result
    assert '<main id="workbench">Controls</main>' in result


def test_saved_prompt_identity_is_canonical_uuid_and_resumes(monkeypatch):
    import uuid
    from types import SimpleNamespace
    from app import comfy_adapter
    record = {'comfy_runs': {}}
    def update(kind, id, **values):
        record.update(values)
    store = SimpleNamespace(get=lambda *args: record, update=update, put=lambda *args: None)
    worker = SimpleNamespace(store=store, check=lambda id: None)
    ids = []
    def execute(graph, id, **kw):
        assert str(uuid.UUID(id)) == id
        ids.append((id, kw['resume']))
        kw['submitted']()
        return {}
    monkeypatch.setattr(comfy_adapter.comfy, 'execute', execute)
    comfy_adapter.execute(worker, 'job', {})
    comfy_adapter.execute(worker, 'job', {})
    assert ids[0][0] == ids[1][0] and [resume for _, resume in ids] == [False, True]

def test_kandinsky_uses_native_scale_and_protected_mask():
    from app.schemas import Upscaling

    plain = Upscaling(model='kandinsky-imagesr', asset_id='a' * 32, factor=1,
                      kandinsky={'timestep': '0.025'}).model_dump()
    graph, _ = graphs.upscale_graph(plain, 'source.png', 640, 480, 'job')
    assert by_kind(graph, 'KandinskyImageSR2Loader')[0]['compute_dtype'] == 'bfloat16'
    detail = by_kind(graph, 'KandinskyImageSR2Upscale')[0]
    assert (detail['upscale_factor'], detail['one_step_t_override']) == ('1', '0.025')
    assert not by_kind(graph, 'ImageScale')

    masked = Upscaling(model='kandinsky-imagesr', asset_id='a' * 32, factor=4, kandinsky={
        'protection_mask_id': 'b' * 32, 'creativity': 6, 'creativity_protect': 2,
        'mask_timestep': '0.17', 'feather': 16, 'tile_batch_size': 2,
    }).model_dump()
    graph, _ = graphs.upscale_graph(masked, 'source.png', 2560, 1920, 'job', protection_mask='mask.png')
    assert by_kind(graph, 'LoadImageMask') == [{'image': 'mask.png', 'channel': 'red'}]
    detail = by_kind(graph, 'KandinskyImageSR2MaskedDualUpscale')[0]
    assert (detail['upscale_factor'], detail['creativity_base'], detail['creativity_protect']) == (4, 6, 2)
    assert (detail['feather_px'], detail['one_step_t_override_protect'], detail['tile_batch_size']) == (16, '0.17', 2)
    assert graph[detail['protect_mask'][0]]['class_type'] == 'LoadImageMask'
    with pytest.raises(ValueError, match='require Kandinsky'):
        Upscaling(asset_id='a' * 32, factor=1)

def test_moss_runs_turbo_regions_and_optional_enhancer_through_native_nodes():
    p = Generation(model='moss-image', prompt='A simple poster', width=1600, height=912,
                   steps=20, guidance=3, seed=14, moss={'enhance': True, 'boxes': [
                       {'x': .1, 'y': .15, 'w': .8, 'h': .25, 'type': 'text', 'text': 'MOSS', 'strict': 1},
                   ]}).model_dump()
    graph, output = graphs.image_graph(p, [], 'job')
    assert by_kind(graph, 'CLIPLoader')[0]['type'] == 'moss_image'
    assert by_kind(graph, 'LoraLoaderModelOnly')[0]['strength_model'] == .7
    assert graph[output]['class_type'] == 'MOSSGenerateLite_SatoDive'
    fields = graph[output]['inputs']
    assert (fields['steps'], fields['cfg'], fields['slg'], fields['save']) == (8, 1, False, True)
    enhancer = graph[fields['prompt'][0]]
    assert enhancer['class_type'] == 'MOSSPromptEnhancerLite_SatoDive'
    assert fields['layout'] == [fields['prompt'][0], 4]
    assert 'MOSS' in enhancer['inputs']['layout']


def test_moss_quality_uses_slg_and_rejects_invalid_regions():
    p = Generation(model='moss-image', prompt='Quiet portrait', seed=1,
                   moss={'turbo': False}).model_dump()
    graph, output = graphs.image_graph(p, ['reference.png'], 'job')
    assert not by_kind(graph, 'LoraLoaderModelOnly')
    fields = graph[output]['inputs']
    assert (fields['steps'], fields['cfg'], fields['slg'], fields['denoise']) == (25, 3, True, .85)
    assert graph[fields['image'][0]]['class_type'] == 'LoadImage'
    with pytest.raises(ValueError, match='inside the canvas'):
        Generation(model='moss-image', prompt='Portrait', moss={'boxes': [
            {'x': .8, 'y': .15, 'w': .3, 'h': .25, 'desc': 'Object'},
        ]})
    with pytest.raises(ValueError, match='require MOSS-Image'):
        Generation(model='qwen21-full', prompt='Portrait', moss={})


@pytest.mark.parametrize('end,kind', [(False, 'WanImageToVideo'), (True, 'WanFirstLastFrameToVideo')])
def test_wan_i2v_lightning_two_expert_schedule(end, kind):
    p = VideoGeneration(model='wan22-i2v-lightning', prompt='make this image come alive', asset_id='a'*32,
                        width=832, height=480, duration=5.9, steps=6, seed=891141188,
                        **({'last_frame_id': 'b'*32} if end else {})).model_dump()
    images = {'first_frame': 'first.png', **({'last_frame': 'last.png'} if end else {})}
    graph, output = graphs.video_graph(p, images, 'job')
    cond = by_kind(graph, kind)[0]
    assert cond['length'] == 93 and (cond['width'], cond['height']) == (832, 480)
    assert ('end_image' in cond) == end
    high, low = by_kind(graph, 'KSamplerAdvanced')
    # shift 3, 6 steps: sigmas 1.0 and .9375 are above the 0.9 boundary.
    assert high['end_at_step'] == low['start_at_step'] == 2
    assert high['add_noise'] == 'enable' and low['add_noise'] == 'disable'
    assert high['sampler_name'] == 'uni_pc' and high['cfg'] == low['cfg'] == 1
    assert [n['unet_name'] for n in by_kind(graph, 'UNETLoader')] == [
        'wamu_v3_i2v_high_noise_14B_fp8_scaled.safetensors', 'wamu_v3_i2v_low_noise_14B_fp8_scaled.safetensors']
    assert {n['shift'] for n in by_kind(graph, 'ModelSamplingSD3')} == {3}
    assert by_kind(graph, 'CreateVideo')[0]['fps'] == 16 and 'audio' not in by_kind(graph, 'CreateVideo')[0]
    assert '静态' in by_kind(graph, 'CLIPTextEncode')[1]['text']
    assert p['fps'] == 16 and not p['generate_audio']


def test_wan_i2v_lightning_requires_start_image_and_valid_size():
    with pytest.raises(ValueError, match='start image'):
        VideoGeneration(model='wan22-i2v-lightning', prompt='x', width=832, height=480)
    with pytest.raises(ValueError, match='multiples of 16'):
        VideoGeneration(model='wan22-i2v-lightning', prompt='x', asset_id='a'*32, width=1024, height=576)


def test_wan_i2v_frames_and_split():
    assert graphs.wan_i2v_frames(5.9) == 93 and graphs.wan_i2v_frames(.2) == 5 and graphs.wan_i2v_frames(20.1) == 321
    assert graphs.wan_i2v_split(4, 3) == 2 and graphs.wan_i2v_split(8, 5) == 3 and graphs.wan_i2v_split(4, 15) == 3
