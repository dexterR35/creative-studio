"""Export the Wan 2.2 I2V 14B Lightning (WAMU v3) ComfyUI workflow that Studio submits.

Writes an API-format graph and a UI-format workflow (drag into ComfyUI or open from the
Workflows sidebar), both validated against the running ComfyUI's /object_info.

    .venv\\Scripts\\python scripts\\export_wan_i2v_workflow.py
"""
import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from app import comfy_graphs  # noqa: E402
from app.config import COMFY_ROOT, COMFY_URL  # noqa: E402
from app.schemas import VideoGeneration  # noqa: E402

NAME = 'Wan22_I2V_14B_Lightning_WAMU_v3'
# Same defaults as the JCisHERE/wan2-2-i2v-v3 Space.
SETTINGS = dict(model='wan22-i2v-lightning', prompt='make this image come alive, cinematic motion, smooth animation',
                asset_id='0' * 32, width=832, height=480, duration=5.0, steps=6, guidance=1, guidance_2=1,
                flow_shift=3, sampler='uni_pc', seed=891141188)
SEED_INPUTS = {'seed', 'noise_seed'}


def build(info, end_frame=False):
    comfy_graphs.comfy.model_name = lambda category, filename: filename
    p = VideoGeneration(**SETTINGS, **({'last_frame_id': '1' * 32} if end_frame else {})).model_dump()
    images = {'first_frame': 'start_frame.png', **({'last_frame': 'end_frame.png'} if end_frame else {})}
    graph, output = comfy_graphs.video_graph(p, images, NAME)
    graph[output]['inputs']['filename_prefix'] = 'video/' + NAME
    for id, node in graph.items():
        spec = info.get(node['class_type'])
        if not spec:
            raise SystemExit(f'ComfyUI is missing node {node["class_type"]}')
        known = {**spec['input'].get('required', {}), **spec['input'].get('optional', {})}
        unknown = {name for name in node['inputs'] if name.split('.')[0] not in known}
        if unknown:
            raise SystemExit(f'{node["class_type"]} has no inputs {sorted(unknown)}')
        for name, value in node['inputs'].items():
            if name not in known:
                continue
            options = known[name][0]
            if isinstance(options, list) and options and not isinstance(value, list) and value not in options \
                    and node['class_type'] not in {'UNETLoader', 'CLIPLoader', 'VAELoader', 'LoadImage'}:
                raise SystemExit(f'{node["class_type"]}.{name}={value!r} not in {options}')
    return graph


def to_ui(graph, info):
    nodes, links, link_id = [], [], 0
    outputs = {}
    for id, node in graph.items():
        spec = info[node['class_type']]
        outputs[id] = [dict(name=name, type=kind, links=[]) for name, kind in zip(spec['output_name'], spec['output'])]
    for index, (id, node) in enumerate(graph.items()):
        spec = info[node['class_type']]
        order = spec['input_order'] if 'input_order' in spec else {k: list(v) for k, v in spec['input'].items()}
        definitions = {**spec['input'].get('required', {}), **spec['input'].get('optional', {})}
        inputs, widgets = [], []
        for name in [*order.get('required', []), *order.get('optional', [])]:
            kind = definitions[name][0]
            widget = isinstance(kind, list) or kind in {'INT', 'FLOAT', 'STRING', 'BOOLEAN', 'COMBO', 'COMFY_DYNAMICCOMBO_V3'}
            value = node['inputs'].get(name)
            if isinstance(value, list) and len(value) == 2 and isinstance(value[0], str):
                link_id += 1
                source, slot = value
                outputs[source][slot]['links'].append(link_id)
                links.append([link_id, int(source), slot, int(id), len(inputs), outputs[source][slot]['type']])
                inputs.append(dict(name=name, type=kind if isinstance(kind, str) else 'COMBO', link=link_id,
                                   **({'widget': {'name': name}} if widget else {})))
            elif widget and not (name not in node['inputs'] and kind == 'COMFY_DYNAMICCOMBO_V3'):
                default = definitions[name][1].get('default') if len(definitions[name]) > 1 else None
                widgets.append(value if name in node['inputs'] else default if default is not None else (kind[0] if isinstance(kind, list) and kind else ''))
                widgets.extend(v for k, v in node['inputs'].items() if k.startswith(name + '.'))
                if name in SEED_INPUTS:
                    # The low-noise pass adds no noise; only the first sampler's seed matters.
                    widgets.append('randomize' if node['inputs'].get('add_noise', 'enable') == 'enable' else 'fixed')
                if name == 'image' and node['class_type'] == 'LoadImage':
                    widgets.append('image')
        nodes.append(dict(id=int(id), type=node['class_type'], pos=[(index % 5) * 380, (index // 5) * 420], size=[340, 160],
                          flags={}, order=index, mode=0, inputs=inputs, outputs=outputs[id], title=node['_meta']['title'],
                          properties={'Node name for S&R': node['class_type']}, widgets_values=widgets))
    return dict(last_node_id=len(nodes), last_link_id=link_id, nodes=nodes, links=links, groups=[], config={},
                extra={'note': 'Wan 2.2 I2V 14B Lightning (WAMU v3): 6 steps, UniPC/simple, shift 3, CFG 1/1, 16 fps, '
                               'high-noise expert until sigma 0.9 then low-noise expert.'}, version=0.4)


def main():
    info = httpx.get(COMFY_URL + '/object_info', timeout=60).json()
    destinations = [ROOT / 'docs' / 'comfyui', COMFY_ROOT / 'user' / 'default' / 'workflows']
    for end_frame in (False, True):
        graph = build(info, end_frame)
        name = NAME + ('_FirstLast' if end_frame else '')
        for folder in destinations:
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f'{name}.json').write_text(json.dumps(to_ui(graph, info), indent=2, ensure_ascii=False), encoding='utf-8')
        (destinations[0] / f'{name}_api.json').write_text(json.dumps(graph, indent=2, ensure_ascii=False), encoding='utf-8')
        print('wrote', name)


if __name__ == '__main__':
    main()
