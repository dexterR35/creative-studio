export type Transform = { x: number; y: number; scale_x: number; scale_y: number; rotation: number };
export type StudioLayer = { id: string; type: 'image'|'text'|'shape'; name: string; asset_id: string|null; mask_id: string|null; mask_enabled?: boolean; mask_feather?: number; artboard_id?: string|null; brightness?: number; contrast?: number; saturation?: number; blur?: number; visible: boolean; locked: boolean; opacity: number; blend_mode: GlobalCompositeOperation; transform: Transform; width: number; height: number; text: string; fill: string; font_size: number; font_family: string };
export type Artboard = {id:string;name:string;x:number;y:number;width:number;height:number;background:string|null};
export type StudioDocument = { schema_version: 1; id: string; name: string; width: number; height: number; layers: StudioLayer[]; generation_id: string|null; artboards?:Artboard[] };
export type Asset = { id: string; name: string; width: number; height: number; url: string; generation_id: string|null; created_at: string };
export type MossBox = { x:number; y:number; w:number; h:number; type:'object'|'character'|'text'; desc:string; text:string; strict:number };
export type MossSettings = { boxes:MossBox[]; turbo:boolean; lora_strength:number; slg:boolean; enhance:boolean; creativity:number; denoise:number };
export type GenerationParams = { moss?:MossSettings; reference_ids?: string[]; prompt: string; negative_prompt: string; model: string; width: number; height: number; steps: number; guidance: number; seed: number };
export type Job = { id: string; type: string; status: string; stage: string; progress: number; payload: GenerationParams & {duration?:number;fps?:number;generate_audio?:boolean;last_frame_id?:string|null}; result: {asset_id?: string; url?: string; source_asset_id?:string; mask_id?:string;video_id?:string;duration?:number;fps?:number;frames?:number;generate_audio?:boolean}|null; error: string|null; created_at: string; metrics: Record<string, number> };
export type Model = { family?: string; id: string; name: string; installed: boolean; loaded: boolean; precision: string; license?: string; license_url?: string; task?: 'image'|'video'|'upscale'|'prompt'; description?: string; max_output_pixels?:number; upscale_options?:{attention:string[]}; runnable?: boolean; runtime_available?: boolean; validated?: boolean; status?: string; download_blocked_reason?: string; missing_bytes?: number; reused_bytes?: number; components?: {path: string; size: number; present: boolean; downloadable: boolean}[] };
export type PromptProvider = 'flux3';
export type PromptStatus = {available:boolean;official_only?:boolean;provider:PromptProvider|null;model:string|null;label?:string;instructions?:string;needs_restart?:boolean;message?:string|null;official?:{installed:boolean;runtime_available:boolean;model_id:string;missing_bytes?:number;engine?:'transformers'|'comfy';precision?:string}};
export type GPU = { available: boolean; name: string; total_mb: number; used_mb: number; utilization: number; temperature: number; ram_used_gb: number; ram_total_gb: number };
export type Campaign = {id: string; name: string; description: string; document_ids: string[]};
export type Preset = {id: string; name: string; kind: 'style'|'character'; prompt: string; notes: string};
export const uid = () => crypto.randomUUID().replaceAll('-', '');
export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}
async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch('/api/v1' + path, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({detail: response.statusText}));
    const detail = body.detail;
    const message = typeof detail === 'string' ? detail : Array.isArray(detail)
      ? detail.map((item: {loc?: (string|number)[]; msg?: string}) => `${item.loc?.slice(1).join(' › ') || 'Input'}: ${item.msg || 'Invalid value'}`).join('; ')
      : 'The request could not be completed.';
    throw new ApiError(message, response.status);
  }
  return response.status === 204 ? undefined as T : response.json();
}
const jobPath = /^\/(?:generations(?:\/[a-f0-9]{32}\/regenerate)?|videos|upscales|editing(?:\/variations|\/remove-background)?|models\/[^/]+\/(?:install|unload))$/;
type Submission = { key: string; pending?: Promise<unknown>; result?: unknown; succeeded?: boolean; expires: number };
const submissions = new Map<string, Submission>();
export function api<T>(path: string, options?: RequestInit): Promise<T> {
  if (options?.method?.toUpperCase() !== 'POST' || !jobPath.test(path)) return request<T>(path, options);
  const now = Date.now();
  for (const [id, item] of submissions) if (!item.pending && item.expires < now) submissions.delete(id);
  const fingerprint = path + '\n' + (options.body || '');
  let submission = submissions.get(fingerprint);
  if (submission?.pending) return submission.pending as Promise<T>;
  if (submission?.succeeded) return Promise.resolve(submission.result as T);
  if (!submission) {
    if (submissions.size >= 128) throw new Error('Too many pending requests. Wait before submitting again.');
    submission = {key: uid(), expires: now + 600_000};
    submissions.set(fingerprint, submission);
  }
  const entry = submission;
  const headers = new Headers(options.headers); headers.set('Idempotency-Key', entry.key);
  entry.pending = request<T>(path, {...options, headers}).then(result => {
    entry.result = result; entry.succeeded = true; entry.expires = Date.now() + 1500;
    return result;
  }).catch(error => {
    // A lost response may still have enqueued a job. Reuse its key on explicit retry.
    if (error instanceof ApiError && error.status < 500) submissions.delete(fingerprint);
    throw error;
  }).finally(() => { entry.pending = undefined; });
  return entry.pending as Promise<T>;
}
export const json = (method: string, value?: unknown): RequestInit => ({ method, headers: {'Content-Type': 'application/json'}, body: value === undefined ? undefined : JSON.stringify(value, (key, input) => {
  if (typeof input === 'number' && !Number.isFinite(input)) throw new Error(`${key || 'Input'}: Enter a valid number.`);
  return input;
}) });
export async function upload(file: Blob, name = 'image.png') {
  const form = new FormData(); form.append('file', file, name);
  return api<Asset>('/assets', {method: 'POST', body: form});
}
export function download(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob); const a = document.createElement('a'); a.href = url; a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export const makeLayer = (type: StudioLayer['type'], values: Partial<StudioLayer> = {}): StudioLayer => ({id: uid(), type, name: type === 'text' ? 'Headline' : type === 'image' ? 'Image' : 'Shape', asset_id: null, mask_id: null, visible: true, locked: false, opacity: 1, blend_mode: 'source-over', transform: {x: 0, y: 0, scale_x: 1, scale_y: 1, rotation: 0}, width: 400, height: 150, text: 'Your headline', fill: '#ead7a1', font_size: 80, font_family: 'Arial', ...values});
export const makeDocument = (values: Partial<StudioDocument> = {}): StudioDocument => ({schema_version: 1, id: uid(), name: 'Untitled composition', width: 1024, height: 1024, layers: [], generation_id: null, ...values});
