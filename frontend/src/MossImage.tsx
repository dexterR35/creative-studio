import { useRef, useState, type PointerEvent } from 'react';
import { GripHorizontal, Plus, Scan, Trash2 } from 'lucide-react';
import type { GenerationParams, MossBox, MossSettings } from './api';
import './MossImage.css';

export const mossDefaults: MossSettings = { boxes: [], turbo: true, lora_strength: .7,
  slg: true, enhance: false, creativity: .25, denoise: .85 };

const minSize = .025;
const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value));
const round = (value: number) => Number(value.toFixed(5));
const region = (x: number, y: number, w: number, h: number): MossBox =>
  ({ x, y, w, h, type: 'object', desc: '', text: '', strict: 0 });

type MossProps = { params: GenerationParams; onChange: (params: GenerationParams) => void };

export function MossControls({ params, onChange }: MossProps) {
  const settings = params.moss ?? mossDefaults;
  const update = (patch: Partial<MossSettings>) => onChange({ ...params, moss: { ...settings, ...patch } });
  return <section className="moss-controls" aria-label="MOSS controls">
    <label>Generation mode<select value={settings.turbo ? 'turbo' : 'quality'} onChange={event => {
      const turbo = event.target.value === 'turbo';
      onChange({ ...params, moss: { ...settings, turbo }, steps: turbo ? 8 : 25, guidance: turbo ? 1 : 3 });
    }}><option value="turbo">Turbo · 8 steps</option><option value="quality">Full quality</option></select></label>
    {settings.turbo ? <label>Turbo strength <output>{settings.lora_strength.toFixed(2)}</output>
      <input type="range" min={0} max={1} step={.05} value={settings.lora_strength}
        onChange={event => update({ lora_strength: +event.target.value })}/></label>
      : <label className="check"><input type="checkbox" checked={settings.slg} disabled={params.guidance <= 1}
        onChange={event => update({ slg: event.target.checked })}/> Skip-layer guidance (layer 22)</label>}
    <label className="check"><input type="checkbox" checked={settings.enhance}
      onChange={event => update({ enhance: event.target.checked })}/> Enhance prompt with MOSS</label>
    {settings.enhance && <label>Enhancer creativity <output>{settings.creativity.toFixed(2)}</output>
      <input type="range" min={0} max={1} step={.05} value={settings.creativity}
        onChange={event => update({ creativity: +event.target.value })}/></label>}
    {!!params.reference_ids?.length && <label>Image edit strength <output>{settings.denoise.toFixed(2)}</output>
      <input type="range" min={0} max={1} step={.05} value={settings.denoise}
        onChange={event => update({ denoise: +event.target.value })}/></label>}
  </section>;
}

type Drag = { id: number; mode: 'draw' | 'move' | 'resize'; x: number; y: number; index: number; box: MossBox; next?: MossBox };

export function MossLayout({ params, onChange }: MossProps) {
  const settings = params.moss ?? mossDefaults;
  const { boxes } = settings;
  const [selected, select] = useState(0);
  const [draft, setDraft] = useState<{ index: number; box: MossBox }>();
  const plane = useRef<HTMLDivElement>(null);
  const drag = useRef<Drag | null>(null);
  const box = boxes[selected];
  const put = (next: MossBox[]) => onChange({ ...params, moss: { ...settings, boxes: next } });
  const change = (patch: Partial<MossBox>) => put(boxes.map((item, index) => index === selected ? { ...item, ...patch } : item));
  const point = (event: PointerEvent) => {
    const bounds = plane.current!.getBoundingClientRect();
    return [clamp((event.clientX - bounds.left) / bounds.width, 0, 1),
      clamp((event.clientY - bounds.top) / bounds.height, 0, 1)] as const;
  };

  function start(event: PointerEvent, mode: Drag['mode'], index: number) {
    if (event.button !== 0 || drag.current || (mode === 'draw' && boxes.length >= 12)) return;
    event.stopPropagation();
    const [x, y] = point(event);
    if (mode !== 'draw') select(index);
    drag.current = { id: event.pointerId, mode, x, y, index, box: boxes[index] ?? region(x, y, 0, 0) };
    plane.current!.setPointerCapture(event.pointerId);
  }

  function move(event: PointerEvent) {
    const current = drag.current;
    if (!current || current.id !== event.pointerId) return;
    const [x, y] = point(event);
    const original = current.box;
    const dx = x - current.x, dy = y - current.y;
    let next;
    if (current.mode === 'draw') {
      next = region(Math.min(x, current.x), Math.min(y, current.y), Math.abs(dx), Math.abs(dy));
    } else if (current.mode === 'move') {
      next = { ...original, x: clamp(original.x + dx, 0, 1 - original.w), y: clamp(original.y + dy, 0, 1 - original.h) };
    } else {
      next = { ...original, w: clamp(original.w + dx, minSize, 1 - original.x),
        h: clamp(original.h + dy, minSize, 1 - original.y) };
    }
    current.next = next;
    setDraft({ index: current.index, box: next });
  }

  function end(event: PointerEvent, commit: boolean) {
    const current = drag.current;
    if (!current || current.id !== event.pointerId) return;
    drag.current = null;
    setDraft(undefined);
    const nextBuffer = current.next;
    if (!commit || !nextBuffer || nextBuffer.w < minSize || nextBuffer.h < minSize) return;
    const x = round(nextBuffer.x), y = round(nextBuffer.y);
    const next = { ...nextBuffer, x, y, w: Math.min(round(nextBuffer.w), round(1 - x)),
      h: Math.min(round(nextBuffer.h), round(1 - y)) };
    if (current.mode === 'draw') {
      put([...boxes, next]);
      select(boxes.length);
    } else put(boxes.map((item, index) => index === current.index ? next : item));
  }

  function reorder(delta: number) {
    const nextIndex = selected + delta;
    const next = boxes.slice();
    [next[selected], next[nextIndex]] = [next[nextIndex], next[selected]];
    put(next);
    select(nextIndex);
  }

  function characterSheet() {
    const descriptions = ['Full-body front view', 'Full-body side profile', 'Full-body back view',
      'Close-up of the same character and costume details'];
    onChange({ ...params, width: 1600, height: 912, moss: { ...settings, boxes: descriptions.map((desc, index) => ({
      ...region(index * .25 + .013, .07, .223, .86), type: 'character', desc,
    })) } });
    select(0);
  }

  const visible = boxes.map((item, index) => draft?.index === index ? draft.box : item);
  if (draft?.index === boxes.length) visible.push(draft.box);
  return <section className="moss-layout" aria-labelledby="moss-layout-title">
    <header><h2 id="moss-layout-title"><Scan size={16}/> Image layout</h2>
      <div><button type="button" onClick={characterSheet} disabled={boxes.length > 0}>Character sheet</button>
        <button type="button" disabled={boxes.length >= 12} onClick={() => {
          put([...boxes, region(.12, .12, .3, .3)]); select(boxes.length);
        }}><Plus size={13}/> Add region</button></div></header>
    <div ref={plane} className="moss-layout-plane" aria-label="Draw image layout regions"
      style={{ aspectRatio: params.width + ' / ' + params.height, maxWidth: Math.min(570, 480 * params.width / params.height) }}
      onPointerDown={event => start(event, 'draw', boxes.length)} onPointerMove={move}
      onPointerUp={event => end(event, true)} onPointerCancel={event => end(event, false)}>
      {!visible.length && <span className="moss-layout-hint">Drag to draw a region</span>}
      {visible.map((item, index) => <div key={index} className="moss-layout-box"
        data-kind={item.type} data-selected={index === selected}
        style={{ left: item.x * 100 + '%', top: item.y * 100 + '%', width: item.w * 100 + '%', height: item.h * 100 + '%' }}
        onPointerDown={event => start(event, 'move', index)}>
        <button type="button" onFocus={() => select(index)} onClick={() => select(index)}
          aria-label={`Select region ${index + 1}`}><GripHorizontal size={11}/>{index + 1} · {item.type}</button>
        <span className="moss-resize" onPointerDown={event => start(event, 'resize', index)}/>
      </div>)}
    </div>
    {box && <div className="moss-region-controls">
      <label>Region<select value={selected} onChange={event => select(+event.target.value)}>
        {boxes.map((item, index) => <option key={index} value={index}>{index + 1} · {item.type}</option>)}
      </select></label>
      <label>Type<select value={box.type} onChange={event => {
        const type = event.target.value as MossBox['type'];
        change({ type, ...(type === 'text' ? { strict: 1 } : {}) });
      }}><option value="object">Object</option><option value="character">Character</option><option value="text">Text</option></select></label>
      <label>{box.type === 'text' ? 'Exact text' : 'Region description'}<input maxLength={box.type === 'text' ? 160 : 800}
        value={box.type === 'text' ? box.text : box.desc} onChange={event =>
          change(box.type === 'text' ? { text: event.target.value } : { desc: event.target.value })}/></label>
      <label>Strictness <output>{box.strict.toFixed(2)}</output><input type="range" min={0} max={1} step={.05}
        value={box.strict} onChange={event => change({ strict: +event.target.value })}/></label>
      <div className="moss-region-actions">
        <button type="button" disabled={selected === 0} onClick={() => reorder(-1)}>Send back</button>
        <button type="button" disabled={selected === boxes.length - 1} onClick={() => reorder(1)}>Bring forward</button>
        <button type="button" onClick={() => { put(boxes.filter((_, index) => index !== selected)); select(Math.max(0, selected - 1)); }}><Trash2 size={13}/> Remove</button>
      </div>
    </div>}
  </section>;
}
