import { localControls } from './access';
import { useState } from 'react';
import { Check, ChevronDown, Download, RefreshCw, X } from 'lucide-react';
import { api, GPU, Job, json, Model } from './api';
import { hiddenModels, modelTagline } from './image-models';
import { ModelIcon, modelState } from './ModelPicker';
import { StudioPlans } from './StudioPlans';
import { ComfyModels, type ComfyStudio, type MotionDraft } from './ComfyStudios';

const filters = [['all', 'All models'], ['image', 'Image'], ['upscale', 'Upscale'], ['video', 'Video'], ['prompt', 'Prompts']] as const;
const gb = (bytes: number) => (bytes / 1024 ** 3).toFixed(bytes >= 1024 ** 3 ? 1 : 2) + ' GB';

export function ModelManager({models:allModels,jobs,gpu,onRefresh,onError,onWorkbench,initialView='available'}: {models: Model[]; jobs:Job[]; gpu:GPU|null; onRefresh:()=>Promise<void>; onError:(error:string)=>void;onWorkbench:(studio:ComfyStudio,draft?:MotionDraft)=>void;initialView?:'available'|'future'|'connected'}) {
  const models=allModels.filter(m=>!hiddenModels.has(m.id));
  const [pending,setPending]=useState<string|null>(null);
  const [view,setView]=useState(initialView);
  const [filter,setFilter]=useState<typeof filters[number][0]>('all');
  const install=async(id:string)=>{setPending(id);try{await api('/models/'+id+'/install',json('POST'));await onRefresh();}catch(e){onError((e as Error).message);}finally{setPending(null);}};
  const cancel=async(id:string)=>{try{await api('/jobs/'+id+'/cancel',json('POST'));await onRefresh();}catch(e){onError((e as Error).message);}};
  const task=(m:Model)=>m.task||'image';
  const visible=models.filter(m=>filter==='all'||task(m)===filter);
  const verified=models.filter(m=>m.validated).length;
  const installed=models.filter(m=>m.installed).length;
  const vram=gpu?Math.round(gpu.used_mb/gpu.total_mb*100):0;

  const viewTabs=<div className="models-view-tabs" aria-label="Model catalogs"><button className={view==='available'?'selected':''} onClick={()=>setView('available')}>Installed & downloads</button><button className={view==='future'?'selected':''} onClick={()=>setView('future')}>Future models</button><button className={view==='connected'?'selected':''} onClick={()=>setView('connected')}>Camera, motion & scene</button></div>;
  if(view==='connected')return <>{viewTabs}<ComfyModels onOpen={onWorkbench} onError={onError}/></>;
  if(view==='future')return <>{viewTabs}<StudioPlans models={allModels} initialVram={gpu?.total_mb?Math.round(gpu.total_mb/1024):16}/></>;
  return <>{viewTabs}
  <div className="page-heading"><div><div className="eyebrow">{localControls?'YOUR LOCAL CREATIVE ENGINE':'AVAILABLE MODELS'}</div><h1>Models</h1><p>{localControls?'Reuse your existing weights. Download only what’s missing.':'Models available in this Studio.'}</p></div><button onClick={()=>void onRefresh().catch(e=>onError(e.message))}><RefreshCw size={15}/> Refresh</button></div>
  <div className={'mini-stats'+(!localControls?' remote-summary':'')}>
    <div><small>Installed</small><strong>{installed}<span>/ {models.length}</span></strong></div>
    <div><small>Verified here</small><strong>{verified}<span>models</span></strong></div>
    {localControls&&<div className="wide"><small>{gpu?.name.replace('NVIDIA GeForce ','')||'Checking GPU…'}</small><strong>{gpu?(gpu.used_mb/1024).toFixed(1):'—'}<span>/ {gpu?(gpu.total_mb/1024).toFixed(0):'—'} GB VRAM</span></strong><div className="meter"><span style={{width:vram+'%'}}/></div></div>}
    <div><small>Queue</small><strong>1<span>GPU job at a time</span></strong></div>
  </div>
  <div className="segmented" role="tablist" aria-label="Filter models">{filters.map(([id,label])=><button role="tab" aria-selected={filter===id} key={id} className={filter===id?'selected':''} onClick={()=>setFilter(id)}>{label}<span>{id==='all'?models.length:models.filter(m=>task(m)===id).length}</span></button>)}</div>
  <div className="model-catalog compact">{visible.map(model=>{
    const job=jobs.find(j=>j.type==='install'&&(j.payload as unknown as {model_id:string}).model_id===model.id);
    const running=job&&['queued','running','cancelling'].includes(job.status);
    const state=modelState(model);
    const total=(model.components||[]).reduce((sum,f)=>sum+f.size,0);
    const setupRequired=!model.installed&&(model.download_blocked_reason || (model.components?.some(file=>!file.present&&!file.downloadable)?'Some required files need manual setup. Get them from the model page, then Refresh.':null));
    const vramPeak=(model as Model&{validation?:{peak_vram_mb?:number}}).validation?.peak_vram_mb;
    return <article className={'model-tile '+state} key={model.id}>
      <header><span className="catalog-icon"><ModelIcon task={model.task} size={16}/></span><span className={'state-badge '+state}>{state==='verified'?<><Check size={11}/> Verified</>:state==='installed'?'Installed':'Not installed'}</span></header>
      <h2 title={model.name}>{model.name}</h2>
      <p className="model-tile-tag">{model.description||modelTagline(model.id)}</p>
      <dl><div><dt>Type</dt><dd>{task(model)==='video'?'Video':task(model)==='upscale'?'Upscale':task(model)==='prompt'?'Prompt expansion':'Image'}</dd></div><div><dt>Precision</dt><dd>{model.precision}</dd></div>{total>0&&<div><dt>Size</dt><dd>{gb(total)}</dd></div>}{localControls&&vramPeak&&<div><dt>Peak VRAM</dt><dd>{(vramPeak/1024).toFixed(1)} GB</dd></div>}</dl>
      {!localControls?(!model.installed&&<p className="small muted">Only the Studio owner can install this model.</p>):running?<div className="download-progress"><div className="row between"><span>{job.stage}</span><span>{job.progress}%</span></div><div className="meter"><span style={{width:job.progress+'%'}}/></div><button onClick={()=>void cancel(job.id)}><X size={13}/> Cancel</button></div>
        :setupRequired?<div className="model-setup">{model.license_url&&<a className="button full" href={model.license_url} target="_blank" rel="noreferrer">Get required files</a>}<p>{setupRequired}</p></div>:!model.installed&&model.components?<button className="primary full" disabled={pending===model.id} onClick={()=>void install(model.id)}><Download size={14}/>{pending===model.id?'Queuing…':`Download ${gb(model.missing_bytes||0)}`}</button>:null}
      {!model.runtime_available&&model.components&&<p className="error-text">{model.status||'Connect ComfyUI on port 8188 and check its workflow nodes.'}</p>}
      {localControls&&!model.installed&&!setupRequired&&job?.status==='failed'&&<p className="error-text">{job.error}</p>}
      {model.components&&<details className="model-files"><summary>{model.components.length} file{model.components.length>1?'s':''}{model.reused_bytes?` · ${gb(model.reused_bytes)} reused`:''}<ChevronDown size={13}/></summary><div className="component-list">{model.components.map(file=><div key={file.path}><span className={'component-dot '+(file.present?'present':'')}>{file.present?<Check size={11}/>:<Download size={11}/>}</span><div><strong>{file.path.replaceAll('\\','/').split('/').at(-1)}</strong></div><span>{gb(file.size)}</span></div>)}</div><p className="license-line">{model.license_url?<a href={model.license_url} target="_blank" rel="noreferrer">{model.license}</a>:model.license}</p></details>}
    </article>;
  })}</div>
  <div className="notice">{localControls?'Models run with compatible local libraries. Their original files stay unchanged.':'Generation uses the Studio owner’s computer. Model downloads and system controls are available only to the owner locally.'}</div></>;
}
