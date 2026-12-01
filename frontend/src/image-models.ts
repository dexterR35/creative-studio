import type { GenerationParams } from './api';

export function generationInputIssue(params: GenerationParams): string | null {
  if (!params.prompt.trim()) return 'Enter a prompt.';
  if ([params.prompt, params.negative_prompt].some(text => text.length > 4000 || /[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/.test(text))) return 'Prompts must be within 4,000 characters and contain no control characters.';
  if (!Number.isInteger(params.steps) || params.steps < 1 || params.steps > 80) return 'Steps: use a whole number from 1 to 80.';
  if (!Number.isFinite(params.guidance) || params.guidance < 0 || params.guidance > 20) return 'Guidance: use a number from 0 to 20.';
  if (!Number.isInteger(params.seed) || params.seed < -1 || params.seed > 4294967295) return 'Seed: use −1 for random or a whole number from 0 to 4294967295.';
  const moss = params.model === 'moss-image';
  const maxEdge = moss ? 2048 : 1536;
  const alignment = moss ? 16 : 64;
  if ([params.width, params.height].some(value => !Number.isInteger(value) || value < 256 || value > maxEdge || value % alignment) || params.width * params.height > 1572864)
    return `Resolution: use multiples of ${alignment}, from 256 to ${maxEdge}, with at most 1,572,864 pixels.`;
  if (moss && params.moss?.boxes.some(box => !(box.type === 'text' ? box.text : box.desc).trim()))
    return 'Add a description or exact lettering to each image region.';
  return null;
}

export const imageModelDefaults = (model: string, mossTurbo = true) => model === 'moss-image'
  ? { steps: mossTurbo ? 8 : 25, guidance: mossTurbo ? 1 : 3 }
  : model === 'qwen21-full'
  ? { steps: 40, guidance: 1 }
  : model === 'flux3-klein' ? { steps: 16, guidance: 1 }
  : model === 'z-image-turbo' ? { steps: 8, guidance: 1 }
  : model === 'flux3-klein-base' ? { steps: 50, guidance: 3.5 }
  : model === 'flux2-klein-4b' ? { steps: 4, guidance: 1 } : model === 'qwen21' ? { steps: 8, guidance: 1 } : { steps: 25, guidance: 7 };

/** Bounds supported by Studio's API, separate from the recommended sampling values. */
export const referenceImageSize = (image: { width: number; height: number }) => {
  const scale = Math.min(1, 1024 / Math.max(image.width, image.height));
  return { width: Math.max(256, Math.round(image.width * scale / 64) * 64), height: Math.max(256, Math.round(image.height * scale / 64) * 64) };
};

export const imageModelSettings = (model: string, mossTurbo = true) => {
  const defaults = imageModelDefaults(model, mossTurbo);
  const turbo = model === 'moss-image' && mossTurbo;
  const fixedSteps = turbo || ['qwen21', 'flux2-klein-4b'].includes(model);
  const unusedGuidance = turbo || ['qwen21', 'flux2-klein-4b', 'flux3-klein', 'z-image-turbo'].includes(model);
  return {
    steps: { recommended: defaults.steps, min: fixedSteps ? defaults.steps : 1, max: fixedSteps ? defaults.steps : 80, fixed: fixedSteps },
    guidance: { recommended: defaults.guidance, min: model === 'moss-image' ? 1 : 0, max: model === 'moss-image' ? 10 : 20, unused: unusedGuidance },
  };
};

export const imageModelLabel = (model: string) => ({
  'qwen21-full': 'Qwen 2.1 · Full',
  qwen21: 'Qwen 2.1 · Turbo',
  sdxl: 'SDXL',
  'realesrgan-x4': 'RealESRGAN',
  'ultrasharp-v2': 'UltraSharp V2',
  'nomos8k-dat': 'Nomos8k DAT',
  'seedvr2-3b': 'SeedVR2 · 3B',
  'seedvr2-7b': 'SeedVR2 · 7B',
  'flux2-klein-4b': 'FLUX.2 Klein · 4B',
  'flux3-klein': 'FLUX 3 Klein',
  'flux3-klein-base': 'FLUX 3 Klein · Base',
  'z-image-turbo': 'Z-Image Turbo',
  'moss-image': 'MOSS-Image · 5B',
  diagnostic: 'Diagnostic',
  h3: 'MiniMax H3',
  fasth3: 'FastH3 V2',
  'wan22-5b': 'Wan 2.2 · 5B',
  'wan22-i2v-lightning': 'Wan 2.2 I2V 14B Lightning',
  ltx25: 'LTX-2.5',
  'ltx25-uncensored': 'LTX-2.5 Uncensored Turbo',
}[model] || model);

export const modelTagline = (model: string) => ({
  'qwen21-full': 'Best quality · 40 steps',
  qwen21: 'Fast · 8 steps',
  'flux2-klein-4b': 'Fast · 4 steps',
  'flux3-klein': 'Newest FLUX · 16 steps',
  'flux3-klein-base': 'Max control · 50 steps',
  'z-image-turbo': 'Photoreal · 8 steps',
  'moss-image': 'Region layout · 8-step Turbo',
  sdxl: 'Classic · flexible',
  diagnostic: 'CPU test pattern',
  'realesrgan-x4': 'Balanced · fast',
  'ultrasharp-v2': 'Crisp edges',
  'nomos8k-dat': 'Photo texture',
  'seedvr2-3b': 'Diffusion restore',
  'seedvr2-7b': 'Max detail · slower',
  h3: 'Video + audio · 8 steps',
  fasth3: 'Text or start image · 8 steps + audio',
  'wan22-5b': 'Text or start image · silent video',
  'wan22-i2v-lightning': 'Image to video · 4–8 steps · 16 fps',
  ltx25: 'Newest video · up to 720p',
}[model] || 'Local model');

/** Models kept on the backend but hidden from the studio's lists. */
export const hiddenModels = new Set(['sdxl', 'diagnostic', 'flux2-klein-4b']);
