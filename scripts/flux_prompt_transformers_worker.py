"""Run the official local FLUX 3 upsampler with Transformers NF4 inference.

Small, verified Hugging Face metadata is staged beside a temporary hard link
to the existing BF16 checkpoint. The source model is never changed or copied.
"""
import argparse
from contextlib import contextmanager
import gc
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import traceback


MAX_TOKENS = 3584
RESERVE_BYTES = 2*1024**3
METADATA_FILES = (
    'config.json', 'generation_config.json', 'tokenizer.json', 'tokenizer_config.json',
    'chat_template.jinja', 'preprocessor_config.json', 'processor_config.json',
    'video_preprocessor_config.json',
)


@contextmanager
def local_model_folder(model_path, metadata_path, temporary_root):
    with tempfile.TemporaryDirectory(prefix='flux-pup-hf-', dir=temporary_root) as work:
        folder = Path(work)
        for name in METADATA_FILES:
            source = metadata_path/name
            if not source.is_file():
                raise ValueError(f'The official prompt model metadata is missing: {name}')
            shutil.copy2(source, folder/name)
        try:
            os.link(model_path, folder/'model.safetensors')
        except OSError as exc:
            raise ValueError('Cannot stage the official prompt model without duplicating it. '
                             'Keep its weights and the Studio temporary folder on the same drive.') from exc
        yield folder


def presence_penalty_processor(base_class, prompt_length, penalty=1.5):
    """Apply BFL's presence penalty to generated tokens, once per token id."""
    class GeneratedPresencePenalty(base_class):
        def __call__(self, input_ids, scores):
            for batch in range(input_ids.shape[0]):
                generated = input_ids[batch, prompt_length:].unique()
                scores[batch, generated] -= penalty
            return scores
    return GeneratedPresencePenalty()


def expand(request):
    model_path = Path(request['model_path']).resolve(strict=True)
    metadata_path = Path(request['metadata_path']).resolve(strict=True)
    packages_path = Path(request['python_packages_path']).resolve(strict=True)
    target = Path(request['output_path'])
    if not model_path.is_file() or model_path.suffix.lower() != '.safetensors':
        raise ValueError('The verified local FLUX prompt upsampler weights are unavailable.')
    if not metadata_path.is_dir() or not packages_path.is_dir():
        raise ValueError('The local FLUX prompt upsampler runtime is unavailable.')
    prompt, system_prompt = request['prompt'], request['system_prompt']
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError('Enter a prompt to expand.')
    if not isinstance(system_prompt, str) or not system_prompt.strip():
        raise ValueError('The FLUX prompt upsampler system prompt is missing.')

    for name in ('HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE', 'HF_HUB_DISABLE_TELEMETRY'):
        os.environ[name] = '1'
    sys.path.insert(0, str(packages_path))
    import torch
    from transformers import (
        AutoProcessor, BitsAndBytesConfig, LogitsProcessor, LogitsProcessorList,
        Qwen3_5ForConditionalGeneration,
    )
    if not torch.cuda.is_available():
        raise ValueError('The NF4 FLUX prompt upsampler requires an available NVIDIA CUDA GPU.')
    free_bytes, _ = torch.cuda.mem_get_info(0)
    budget = free_bytes-RESERVE_BYTES
    if budget <= 0:
        raise ValueError('Not enough free GPU memory for the FLUX prompt upsampler and its 2 GB reserve.')
    torch.cuda.reset_peak_memory_stats()
    quantization = BitsAndBytesConfig(
        load_in_4bit=True, bnb_4bit_quant_type='nf4',
        bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.bfloat16,
    )
    with local_model_folder(model_path, metadata_path, target.parent) as folder:
        model = processor = inputs = output = None
        try:
            print('Loading the official FLUX 3 prompt upsampler in NF4', flush=True)
            processor = AutoProcessor.from_pretrained(str(folder), local_files_only=True, trust_remote_code=False)
            model = Qwen3_5ForConditionalGeneration.from_pretrained(
                str(folder), quantization_config=quantization, dtype=torch.bfloat16,
                device_map={'': 0}, max_memory={0: budget}, attn_implementation='sdpa',
                local_files_only=True, trust_remote_code=False,
            ).eval()
            if any(str(device) not in {'0', 'cuda', 'cuda:0'}
                   for device in getattr(model, 'hf_device_map', {}).values()):
                raise RuntimeError('The NF4 prompt model did not fit on the GPU. CPU and disk offloading are disabled.')
            messages = [{'role': 'system', 'content': system_prompt}, {'role': 'user', 'content': prompt}]
            inputs = processor.apply_chat_template(
                messages, add_generation_prompt=True, tokenize=True, return_dict=True,
                return_tensors='pt', enable_thinking=False,
            ).to('cuda:0')
            prompt_length = inputs['input_ids'].shape[-1]
            penalties = LogitsProcessorList([presence_penalty_processor(LogitsProcessor, prompt_length)])
            print('Expanding the image prompt', flush=True)
            with torch.inference_mode():
                output = model.generate(**inputs, max_new_tokens=MAX_TOKENS,
                                        do_sample=False, use_cache=True, logits_processor=penalties)
            generated = output[0, prompt_length:]
            caption = processor.decode(generated, skip_special_tokens=True).strip()
            if not caption:
                raise RuntimeError('The official FLUX prompt upsampler returned an empty caption.')
            result = {'prompt': caption, 'tokens': int(generated.shape[-1]), 'input_tokens': int(prompt_length), 'output_tokens': int(generated.shape[-1]),
                      'peak_vram_mb': round(torch.cuda.max_memory_allocated()/1024**2)}
            temporary = target.with_suffix('.tmp')
            temporary.write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')
            temporary.replace(target)
            return result
        finally:
            del model, processor, inputs, output
            gc.collect()
            torch.cuda.empty_cache()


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
