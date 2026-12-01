import { useRef, useState, type PointerEvent, type RefObject } from 'react';
import type { Asset } from './api';

export type KandinskySettings = {
  creativity: number;
  creativity_protect: number;
  feather: number;
  overlap: number;
  tile_batch_size: number;
  decode: string;
  precision: string;
  attention: string;
  timestep: string;
  mask_timestep: string;
  exact_mode: boolean;
};

export const kandinskyDefaults: KandinskySettings = {
  creativity: 4, creativity_protect: 2, feather: 24, overlap: .25, tile_batch_size: 1,
  decode: 'bf16_fused_pixel_blend', precision: 'bfloat16', attention: 'default',
  timestep: 'auto', mask_timestep: 'auto', exact_mode: false,
};

const timesteps = ['auto', '0.005', '0.01', '0.015', '0.02', '0.025', '0.035', '0.05', '0.07', '0.086',
  '0.1', '0.118', '0.134', '0.15', '0.17', '0.18', '0.1885', '0.207', '0.21', '0.2255', '0.244',
  '0.27', '0.278', '0.3', '0.312', '0.346', '0.38'];
const decodeLabels = {
  bf16_fused_pixel_blend: 'BF16 pixel blend', fast_pixel_blend: 'Fast pixel blend',
  fast_latent_blend: 'Fast latent blend', exact_stock_pixel_blend: 'Reference pixel blend',
};

function TimestepSelect({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) {
  return <label>{label}<select value={value} onChange={e => onChange(e.target.value)}>
    {timesteps.map(step => <option key={step} value={step}>{step === 'auto' ? 'Auto · follows Creativity' : step}</option>)}
  </select></label>;
}

type Controls = {
  settings: KandinskySettings; onChange: (value: KandinskySettings) => void;
  protect: boolean; onProtect: (value: boolean) => void; outside: number; onOutside: (value: number) => void;
  attention: string[]; canPaint: boolean; editing: boolean; onEdit: () => void; painted: boolean; busy: boolean;
};

export function KandinskyControls({ settings, onChange, protect, onProtect, outside, onOutside,
  attention, canPaint, editing, onEdit, painted, busy }: Controls) {
  const update = <K extends keyof KandinskySettings>(key: K, value: KandinskySettings[K]) =>
    onChange({ ...settings, [key]: value });
  const creativity = protect ? outside : settings.creativity;
  const setCreativity = (value: number) => protect ? onOutside(value) : update('creativity', value);
  return <fieldset className="kandinsky-controls" disabled={busy}>
    <div className="kandinsky-presets" role="group" aria-label="Creativity presets">
      {([['Faithful', 2], ['Balanced', 4], ['Texture', 6]] as const).map(([label, value]) =>
        <button key={label} type="button" aria-pressed={settings.timestep === 'auto' && creativity === value}
          onClick={() => {
            if (protect) onOutside(value);
            onChange({ ...settings, timestep: 'auto', creativity: protect ? settings.creativity : value });
          }}>{label}</button>)}
    </div>
    <label>{protect ? 'Creativity outside mask' : 'Creativity'} <output>{creativity}</output>
      <input type="range" min={0} max={8} value={creativity} disabled={settings.timestep !== 'auto'} onChange={e => setCreativity(+e.target.value)}/>
    </label>
    <label className="check"><input type="checkbox" checked={protect} onChange={e => onProtect(e.target.checked)}/> Protect details</label>
    {protect && <>
      <button type="button" disabled={!canPaint} aria-pressed={editing} onClick={onEdit}>{editing ? 'Done painting' : 'Paint protection mask'}</button>
      <p className="upscale-help">{painted ? 'Painted areas use the inside-mask settings.' : 'Paint faces, logos or lettering in the preview.'}</p>
      <label>Creativity inside mask <output>{settings.creativity_protect}</output>
        <input type="range" min={0} max={8} value={settings.creativity_protect} disabled={settings.mask_timestep !== 'auto'}
          onChange={e => update('creativity_protect', +e.target.value)}/></label>
      <label>Mask feather <output>{settings.feather} px</output>
        <input type="range" min={0} max={128} step={2} value={settings.feather} onChange={e => update('feather', +e.target.value)}/></label>
    </>}
    <details className="kandinsky-advanced"><summary>Advanced settings</summary>
      <label>Tile overlap <output>{Math.round(settings.overlap * 100)}%</output>
        <input type="range" min={0} max={75} step={5} value={Math.round(settings.overlap * 100)}
          onChange={e => update('overlap', +e.target.value / 100)}/></label>
      <label>Tiles processed at once<select value={settings.tile_batch_size} onChange={e => update('tile_batch_size', +e.target.value)}>
        {Array.from({ length: 8 }, (_, index) => <option key={index + 1}>{index + 1}</option>)}
      </select></label>
      <label>Decode mode<select value={settings.decode} onChange={e => update('decode', e.target.value)}>
        {Object.entries(decodeLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </select></label>
      <label>Compute precision<select value={settings.precision} onChange={e => update('precision', e.target.value)}>
        <option value="bfloat16">BF16</option><option value="auto">Auto</option><option value="float16">FP16</option>
      </select></label>
      <label>Attention backend<select value={settings.attention} onChange={e => update('attention', e.target.value)}>
        <option value="default">Engine default</option>
        {attention.map(value => <option key={value} value={value}>{value === 'pytorch attention' ? 'PyTorch' : 'Comfy Kitchen (INT8)'}</option>)}
      </select></label>
      <TimestepSelect label={protect ? 'Outside mask timestep' : 'Timestep override'} value={settings.timestep}
        onChange={value => update('timestep', value)}/>
      {protect && <TimestepSelect label="Inside mask timestep" value={settings.mask_timestep}
        onChange={value => update('mask_timestep', value)}/>}
      <label className="check"><input type="checkbox" checked={settings.exact_mode} onChange={e => update('exact_mode', e.target.checked)}/>
        Exact transformer mode</label>
    </details>
  </fieldset>;
}

type MaskProps = {
  source: Asset; visible: boolean; canvas: RefObject<HTMLCanvasElement | null>;
  onPainted: (hasPaint: boolean) => void; onDone: () => void;
};

export function KandinskyMask({ source, visible, canvas, onPainted, onDone }: MaskProps) {
  const [erase, setErase] = useState(false);
  const [size, setSize] = useState(30);
  const stroke = useRef<{ id: number; x: number; y: number } | null>(null);
  const scale = Math.min(1, 1536 / Math.max(source.width, source.height));
  const width = Math.max(1, Math.round(scale * source.width));
  const height = Math.max(1, Math.round(scale * source.height));

  function paint(event: PointerEvent<HTMLCanvasElement>, starting: boolean) {
    const element = event.currentTarget;
    const previous = stroke.current;
    if (starting ? event.button !== 0 || previous !== null : previous?.id !== event.pointerId) return;
    const bounds = element.getBoundingClientRect();
    const ratioX = element.width / bounds.width;
    const x = (event.clientX - bounds.left) * ratioX;
    const y = (event.clientY - bounds.top) * element.height / bounds.height;
    const context = element.getContext('2d', { willReadFrequently: true });
    if (!context) return;
    if (starting) element.setPointerCapture(event.pointerId);
    context.globalCompositeOperation = erase ? 'destination-out' : 'source-over';
    context.strokeStyle = context.fillStyle = '#ff51b8';
    context.lineWidth = ratioX * size;
    context.lineCap = 'round';
    context.beginPath();
    if (previous) {
      context.moveTo(previous.x, previous.y);
      context.lineTo(x, y);
      context.stroke();
    } else {
      context.arc(x, y, context.lineWidth / 2, 0, Math.PI * 2);
      context.fill();
    }
    stroke.current = { id: event.pointerId, x, y };
  }

  function finish(event: PointerEvent<HTMLCanvasElement>) {
    if (stroke.current?.id !== event.pointerId) return;
    stroke.current = null;
    const context = event.currentTarget.getContext('2d', { willReadFrequently: true });
    const pixels = context?.getImageData(0, 0, width, height).data;
    if (!pixels) return;
    let painted = false;
    for (let index = 3; index < pixels.length; index += 4) {
      if (pixels[index]) { painted = true; break; }
    }
    onPainted(painted);
  }

  function clear() {
    canvas.current?.getContext('2d', { willReadFrequently: true })?.clearRect(0, 0, width, height);
    onPainted(false);
  }

  return <section className="kandinsky-mask" hidden={!visible} aria-label="Protection mask editor">
    <div className="kandinsky-mask-plane" style={{ maxWidth: Math.min(900, 510 * source.width / source.height) }}>
      <img src={source.url} alt="Source for protection mask" draggable={false}/>
      <canvas ref={canvas} width={width} height={height} aria-label="Paint protection mask"
        onPointerDown={event => paint(event, true)} onPointerMove={event => paint(event, false)}
        onLostPointerCapture={finish}/>
    </div>
    <div className="kandinsky-mask-tools" role="group" aria-label="Mask tools">
      <button type="button" aria-pressed={!erase} onClick={() => setErase(false)}>Brush</button>
      <button type="button" aria-pressed={erase} onClick={() => setErase(true)}>Erase</button>
      <label>Size <input type="range" min={1} max={160} value={size} onChange={e => setSize(+e.target.value)}/></label>
      <button type="button" onClick={clear}>Clear</button>
      <button type="button" onClick={onDone}>Done</button>
    </div>
  </section>;
}
