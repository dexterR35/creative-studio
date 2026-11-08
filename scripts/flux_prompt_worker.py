"""Run BFL's dedicated FLUX 3 prompt upsampler in the existing native runtime.

The caller selects and verifies local weights. This process never downloads
models and exits after one caption so FLUX receives the GPU memory afterwards.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import traceback


SAMPLING = {
    'sampling_mode': 'on',
    'temperature': 1.0,
    'top_k': 1,
    'top_p': 0.95,
    'min_p': 0.0,
    'repetition_penalty': 1.0,
    'seed': 0,
    'presence_penalty': 1.5,
}
MAX_TOKENS = 3584


def expand(request):
    model_path = Path(request['model_path']).resolve(strict=True)
    if not model_path.is_file() or model_path.suffix.lower() != '.safetensors':
        raise ValueError('The verified local FLUX prompt upsampler weights are unavailable.')
    prompt = request['prompt']
    system_prompt = request['system_prompt']
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError('Enter a prompt to expand.')
    if not isinstance(system_prompt, str) or not system_prompt.strip():
        raise ValueError('The FLUX prompt upsampler system prompt is missing.')
    runtime = Path(request.get('runtime') or os.environ.get('AICS_NATIVE_RUNTIME_DIR', 'D:/ComfyUI')).resolve()
    if not (runtime/'comfy').is_dir():
        raise ValueError('The configured native model runtime is unavailable.')

    for name in ('HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE', 'HF_HUB_DISABLE_TELEMETRY'):
        os.environ[name] = '1'
    sys.path.insert(0, str(runtime))
    sys.argv = [str(runtime/'main.py'), '--disable-all-custom-nodes', '--disable-partner-nodes',
                '--disable-auto-launch', '--preview-method', 'none', '--reserve-vram', '2',
                '--bf16-text-enc']
    import comfy.options
    comfy.options.enable_args_parsing()
    import torch
    torch.set_grad_enabled(False)
    import folder_paths
    import nodes
    from comfy_extras.nodes_textgen import TextGenerate

    # Comfy bundles the tokenizer. Limit model lookup to the selected verified file's folder.
    folder_paths.folder_names_and_paths['text_encoders'] = (
        [str(model_path.parent)], folder_paths.supported_pt_extensions)
    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
    # The default native memory manager starts oversized encoders in RAM and
    # streams their layers through GPU memory; never force a full GPU load here.
    print('Loading the official FLUX 3 prompt upsampler', flush=True)
    clip = nodes.CLIPLoader().load_clip(model_path.name, 'flux3', device='default')[0]
    print('Expanding the image prompt', flush=True)
    output = TextGenerate.execute(
        clip, prompt, MAX_TOKENS, dict(SAMPLING), thinking=False,
        use_default_template=True, mtp='off', system_prompt=system_prompt,
    )
    caption = output.result[0].strip()
    if not caption:
        raise RuntimeError('The official FLUX prompt upsampler returned an empty caption.')
    result = {'prompt': caption,
              'peak_vram_mb': round(torch.cuda.max_memory_allocated()/1024**2) if torch.cuda.is_available() else 0}
    target = Path(request['output_path'])
    temporary = target.with_suffix('.tmp')
    temporary.write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')
    temporary.replace(target)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request', required=True)
    args = parser.parse_args()
    try:
        request = json.loads(Path(args.request).read_text(encoding='utf-8'))
        expand(request)
        return 0
    except Exception:
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())
