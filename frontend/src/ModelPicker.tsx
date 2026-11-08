import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ArrowUpRight, Box, Check, ChevronDown, Image, Maximize2, Music2, Search, Settings2, Video, WandSparkles, X } from 'lucide-react';
import { Model } from './api';
import { imageModelDefaults, modelTagline } from './image-models';
import { plannedModels, PlannedModel, studioWorkspaces } from './studio-catalog';
import { toolFeatures } from './studio-features';
import { useStudioCatalog } from './StudioCatalogContext';
import './ModelCatalog.css';
import { catalogMatches } from './catalog-search';

export const modelState = (m?: Model) => !m ? 'missing' : m.validated ? 'verified' : m.installed ? 'installed' : 'missing';
export function ModelIcon({ task, size = 15 }: { task?: Model['task']; size?: number }) {
  return task === 'video' ? <Video size={size}/> : task === 'upscale' ? <Maximize2 size={size}/> : task === 'prompt' ? <WandSparkles size={size}/> : <Box size={size}/>;
}
const family = (m: Model) => m.family || (m.id.startsWith('flux') ? 'FLUX' : m.id.startsWith('qwen') ? 'Qwen' : m.name.split(' ')[0]);
const plannedFamily=(model:PlannedModel)=>model.family||model.name.split(' ')[0];

export function ModelPicker({ label, models, value, onChange }: { label: string; models: Model[]; value: string; onChange: (id: string) => void }) {
  const catalog=useStudioCatalog();
  const [open, setOpen] = useState(false);
  const [view,setView]=useState<'models'|'tools'>('models');
  const scope=models[0]?.task||'image';
  const [toolCategory,setToolCategory]=useState(scope==='video'?'Video':'Image');
  const [query, setQuery] = useState('');
  const [selectedFamily, setFamily] = useState('all');
  const [availability, setAvailability] = useState('all');
  const [position, setPosition] = useState({ left: 16, top: 16, width: 640 });
  const trigger = useRef<HTMLButtonElement>(null);
  const menu = useRef<HTMLDivElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const current = models.find(m => m.id === value);
  const close = () => { setOpen(false); trigger.current?.focus(); };
  const show = () => {
    const r = trigger.current!.getBoundingClientRect();
    const width = Math.min(680, window.innerWidth - 32);
    const left = r.right + width + 28 < window.innerWidth ? r.right + 12 : Math.max(16, Math.min(r.left, window.innerWidth - width - 16));
    setPosition({ left, width, top: Math.max(16, Math.min(r.top - 8, window.innerHeight - Math.min(580, window.innerHeight - 32) - 16)) });
    setQuery(''); setFamily('all'); setAvailability('all');setView('models');setToolCategory(scope==='video'?'Video':'Image'); setOpen(true);
  };
  useEffect(() => {
    if (!open) return;
    search.current?.focus();
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { e.preventDefault(); close(); }
      if (e.key === 'Tab') {
        const items = Array.from(menu.current?.querySelectorAll<HTMLElement>('button:not(:disabled),input,select') || []);
        const first = items[0], last = items[items.length - 1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last?.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first?.focus(); }
      }
    };
    const resize = () => close();
    document.addEventListener('keydown', key); window.addEventListener('resize', resize);
    return () => { document.removeEventListener('keydown', key); window.removeEventListener('resize', resize); };
  }, [open]);
  const group=scope==='video'?'Video':scope==='prompt'?'Audio':'Image';
  const related=plannedModels.filter(model=>{
    if(model.scope&&model.scope!==group)return false;
    if(['flux-cinema','ltx-t2v','h3-video'].includes(model.id)&&models.some(item=>item.id===model.backendId))return false;
    if(scope==='upscale')return false;
    return toolFeatures.some(feature=>feature.group===group&&(feature.model===model.id||feature.modelFamily&&feature.modelFamily===model.family))||(group==='Image'&&model.workspace==='image-3d')||(group==='Video'&&['video-tools','cinema'].includes(model.workspace));
  });
  const matches=(text:string)=>catalogMatches(text,query);
  const filtered = models.filter(m => (selectedFamily === 'all' || family(m) === selectedFamily) && (availability === 'all'||availability==='ready'&&m.runnable||availability==='missing'&&!m.installed) && matches(`${m.name} ${modelTagline(m.id)} ${family(m)}`));
  const planned=catalog?related.filter(model=>(selectedFamily==='all'||plannedFamily(model)===selectedFamily)&&['all','planned'].includes(availability)&&matches(`${model.name} ${model.description} ${model.license||''} ${model.capabilities?.join(' ')||''}`)):[];
  const families=Array.from(new Set([...models.map(family),...(catalog?related.map(plannedFamily):[])]));
  const tools=catalog?toolFeatures.filter(feature=>(toolCategory==='all'||feature.group===toolCategory)&&(availability==='all'||availability==='ready'&&feature.mode!=='planned'||availability==='planned'&&feature.mode==='planned')&&matches(`${feature.id} ${feature.aliases?.join(' ')||''} ${feature.name} ${feature.description} ${plannedModels.find(model=>model.id===feature.model)?.name||''}`)):[];
  return <div className="model-picker">
    <span className="model-picker-label">{label}</span>
    <button ref={trigger} type="button" className={'model-select' + (open ? ' open' : '')} aria-haspopup="dialog" aria-expanded={open} aria-label={label} onClick={show}><ModelIcon task={current?.task}/><span className="model-select-text"><strong>{current?.name || 'Choose a model'}</strong></span><ChevronDown size={14}/></button>
    {open && createPortal(<div className="model-picker-backdrop" onClick={close}>
      <div ref={menu} className="model-browser" role="dialog" aria-modal="true" aria-label="Choose model" style={position} onClick={e => e.stopPropagation()}>
        <div className="model-browser-search"><Search size={17}/><input ref={search} aria-label="Search models" placeholder={view==='tools'?'Search tools, effects, workflows…':'Search models and workflow setups…'} value={query} onChange={e => setQuery(e.target.value)}/><button type="button" aria-label="Close model selector" onClick={close}><X size={17}/></button></div>
        {catalog&&<div className="model-catalog-tabs" role="tablist" aria-label="Model selector catalog"><button type="button" role="tab" aria-selected={view==='models'} className={view==='models'?'selected':''} onClick={()=>{setView('models');setAvailability('all');}}>Models</button><button type="button" role="tab" aria-selected={view==='tools'} className={view==='tools'?'selected':''} onClick={()=>{setView('tools');setAvailability('all');}}>Tools & effects</button></div>}
        <div className="model-browser-filters">{view==='models'?<select aria-label="Model family" value={selectedFamily} onChange={e => setFamily(e.target.value)}><option value="all">All families</option>{families.map(f => <option key={f}>{f}</option>)}</select>:<select aria-label="Tool category" value={toolCategory} onChange={event=>setToolCategory(event.target.value)}><option value="all">All categories</option>{['Image','Video','Audio'].map(category=><option key={category}>{category}</option>)}</select>}<select aria-label="Model availability" value={availability} onChange={e => setAvailability(e.target.value)}><option value="all">{view==='models'?'All models':'All tools'}</option><option value="ready">{view==='models'?'Ready to use':'Existing tool handoff'}</option>{view==='models'&&<option value="missing">Needs download</option>}{catalog&&<option value="planned">Setup planned</option>}</select><span>{view==='models'?`${filtered.length} generator models · ${planned.length} setups`:`${tools.length} tools`}</span></div>
        <div className="model-browser-list">
        {view==='models'?<>{!!filtered.length&&<><div className="model-browser-section">GENERATOR MODELS</div><div role="listbox" aria-label={label}>
          {filtered.map(m => <button type="button" role="option" aria-selected={m.id === value} key={m.id} className={'model-browser-row' + (m.id === value ? ' selected' : '')} onClick={() => { onChange(m.id); close(); }}><ModelIcon task={m.task} size={18}/><span className="model-row-copy"><strong>{m.name}</strong><small>{modelTagline(m.id)}</small></span><span className="model-row-badges">{(!m.task || m.task === 'image') && <span>{imageModelDefaults(m.id).steps} steps</span>}<span>{m.precision}</span><span className={m.runnable ? 'ready' : ''}>{m.runnable ? 'Ready' : m.installed ? 'Check setup' : 'Download'}</span></span>{m.id === value ? <Check size={16}/> : <span className="model-row-check"/>}</button>)}
          </div></>}{!!planned.length&&<section aria-label="Planned models and workflows"><div className="model-browser-section model-catalog-section">MODELS & WORKFLOW SETUPS <small>Opens configuration</small></div>{planned.map(model=>{const WorkspaceIcon=studioWorkspaces.find(item=>item.id===model.workspace)!.icon;return <button type="button" className="model-browser-row planned-catalog-row" key={model.id} aria-label={'Configure '+model.name} onClick={()=>{close();catalog?.openModel(model,group);}}><WorkspaceIcon size={18}/><span className="model-row-copy"><strong>{model.name}</strong><small>{model.description}</small></span><span className="model-row-badges">{model.parameters&&<span>{model.parameters}</span>}<span className="catalog-planned-state">Setup planned</span></span><ArrowUpRight size={14}/></button>;})}</section>}{!filtered.length&&!planned.length&&<div className="model-browser-empty">No models match these filters.</div>}</>:<section aria-label="Studio tools and effects">{tools.map(feature=>{const Icon=feature.group==='Video'?Video:feature.group==='Audio'?Music2:Image;return <button type="button" key={feature.id} className="model-browser-row" aria-label={'Open tool '+feature.name} onClick={()=>{close();catalog?.openTool(feature);}}><Icon size={18}/><span className="model-row-copy"><strong>{feature.name}</strong><small>{feature.description}</small></span><span className="model-row-badges"><span className={feature.mode==='planned'?'catalog-planned-state':'ready'}>{feature.mode==='planned'?'Adapter planned':'Open tool'}</span></span><ArrowUpRight size={14}/></button>;})}{!tools.length&&<div className="model-browser-empty">No tools match these filters.</div>}</section>}
        </div>
        <div className="model-browser-footer">{catalog?<><Settings2 size={12}/><span>Generator models select weights. Planned entries open their tool setup. No download starts here.</span></>:'Local models · Your files stay on this computer'}</div>
      </div>
    </div>, document.body)}
  </div>;
}
