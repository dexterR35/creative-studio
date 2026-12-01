import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { Download, Layers, LoaderCircle, Maximize2, Play, RotateCcw, Trash2, X } from 'lucide-react';
import { Asset, download, Job, upload } from './api';
import { GenerationMotion, isActive } from './GenerationMotion';
import { imageModelLabel } from './image-models';
import { LayoutGrid, Rows3 } from 'lucide-react';
import { thumb, useProgressive } from './lazy';

export type ResultActions = {assets:Asset[];onEdit:(asset:Asset)=>void;onUpscale:(asset:Asset)=>void;onTrash:(jobs:Job[])=>Promise<void>;onError:(error:string)=>void;onReuse?:(job:Job)=>void;onCancel?:(job:Job)=>void};

function ResultCard({job,onSelect,selected,selectDisabled,onToggle,...p}:ResultActions&{job:Job;onSelect:(job:Job)=>void;selected:boolean;selectDisabled:boolean;onToggle:()=>void}) {
  const video = useRef<HTMLVideoElement>(null);
  const resolveAsset=async()=>{
    if(job.type!=='video') {
      const asset=p.assets.find(a=>a.id===job.result?.asset_id);
      if(!asset) throw new Error('This image is still being saved. Try again in a moment.');
      return asset;
    }
    const element=video.current;
    if(!element) throw new Error('Open the video first to select a frame.');
    if(element.readyState<2) await new Promise<void>((resolve,reject)=>{
      const timer=window.setTimeout(()=>{element.removeEventListener('loadeddata',ready);reject(new Error('The video frame could not be loaded.'));},10000);
      const ready=()=>{window.clearTimeout(timer);resolve();};element.addEventListener('loadeddata',ready,{once:true});element.load();
    });
    const canvas=document.createElement('canvas');canvas.width=element.videoWidth;canvas.height=element.videoHeight;
    canvas.getContext('2d')!.drawImage(element,0,0);
    const blob=await new Promise<Blob>((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(new Error('Could not extract this frame.')),'image/png'));
    return upload(blob,'Video frame · '+job.payload.prompt.slice(0,60));
  };
  const act=async(kind:'edit'|'upscale')=>{try{const asset=await resolveAsset();if(kind==='edit')p.onEdit(asset);else p.onUpscale(asset);}catch(e){p.onError((e as Error).message);}};
  const save=async()=>{try{const response=await fetch(job.result!.url!);if(!response.ok)throw new Error('Download failed.');download(await response.blob(),`studio-${job.id.slice(0,8)}.${job.type==='video'?'mp4':'png'}`);}catch(e){p.onError((e as Error).message);}};
  return <article className={'result-card '+job.status+(selected?' is-selected':'')}>
    <header className="result-row-heading"><p title={job.payload.prompt}>{job.type==='upscale'?'Upscale':job.payload.prompt||'Untitled creation'}</p><time dateTime={job.created_at}>{new Date(job.created_at).toLocaleDateString(undefined,{month:'short',day:'numeric',timeZone:'Europe/Bucharest'})}</time></header>
    <div className="result-media">{isActive(job)?<GenerationMotion job={job} compact onCancel={()=>p.onCancel?.(job)}/>:<button className="result-visual" aria-label={'Preview '+(job.payload.prompt||'result')} onClick={()=>onSelect(job)} disabled={!job.result?.url}>
      {job.result?.url?(job.type==='video'?<><video ref={video} src={job.result.url+'#t=0.01'} preload="metadata" muted playsInline/><span className="video-play"><Play size={24}/></span></>:<img src={thumb(job.result.url)} alt={job.payload.prompt} loading="lazy" decoding="async"/>):<div className="result-failed"><X size={24}/><strong>{job.status==='failed'?'Couldn’t finish this creation':'Generation cancelled'}</strong><span>{job.error||'Your other creations are safe.'}</span></div>}
      <span className="result-open">View {job.type==='video'?'video':'image'} ↗</span>
    </button>}
      {!isActive(job)&&<label className="result-selection" title="Select creation"><input type="checkbox" aria-label={'Select creation: '+(job.payload.prompt||'Untitled creation')} checked={selected} disabled={selectDisabled} onChange={onToggle}/></label>}
      {job.status==='completed'&&job.result?.url&&<button className="result-download" title="Download result" aria-label="Download result" onClick={()=>void save()}><Download size={15}/></button>}
    </div>
    <div className="result-info"><div className="result-meta"><span>{job.type==='upscale'?imageModelLabel(job.payload.model)+` · ${(job.payload as unknown as {factor?:number}).factor||2}× upscaled`:imageModelLabel(job.payload.model)}</span><span>{job.status==='completed'?p.assets.find(a=>a.id===job.result?.asset_id)?.width||job.payload.width:job.status}{job.status==='completed'&&' × '}{job.status==='completed'&&(p.assets.find(a=>a.id===job.result?.asset_id)?.height||job.payload.height)}</span></div><p title={job.payload.prompt}>{job.payload.prompt}</p>
      <div className="result-actions">{job.status==='completed'&&<><button title={job.type==='video'?'Edit first frame':'Open in editor'} onClick={()=>void act('edit')}><Layers size={14}/>{job.type==='video'?'Edit frame':'Edit'}</button><button title={job.type==='video'?'Upscale first frame':'Send to Upscaler'} onClick={()=>void act('upscale')}><Maximize2 size={14}/>{job.type==='video'?'Upscale frame':'Upscale'}</button></>}{!isActive(job)&&p.onReuse&&job.type==='generation'&&<button title="Reuse prompt and settings" aria-label="Reuse prompt and settings" onClick={()=>p.onReuse?.(job)}><RotateCcw size={14}/></button>}</div>
    </div>
  </article>;
}

export function ResultGrid({jobs,onSelect,...actions}:ResultActions&{jobs:Job[];onSelect:(job:Job)=>void}) {
  const {visible,loader}=useProgressive(jobs);
  const [layout,setLayout]=useState<'rows'|'tiles'>(()=>{try{return localStorage.getItem('creative-studio.results-layout-v2')==='rows'?'rows':'tiles';}catch{return 'tiles';}});
  const [selected,setSelected]=useState<Set<string>>(()=>new Set());
  const [deleting,setDeleting]=useState(false);
  const pending=useRef(false);
  const eligible=jobs.filter(job=>!isActive(job));
  const selectedJobs=eligible.filter(job=>selected.has(job.id));
  const allSelected=eligible.length>0&&selectedJobs.length===eligible.length;
  useEffect(()=>{try{localStorage.setItem('creative-studio.results-layout-v2',layout);}catch{}},[layout]);
  useEffect(()=>{
    const available=new Set(jobs.filter(job=>!isActive(job)).map(job=>job.id));
    setSelected(current=>{const next=new Set([...current].filter(id=>available.has(id)));return next.size===current.size?current:next;});
  },[jobs]);
  const toggle=(id:string)=>setSelected(current=>{const next=new Set(current);if(next.has(id))next.delete(id);else next.add(id);return next;});
  const remove=async()=>{
    if(pending.current||!selectedJobs.length)return;
    pending.current=true;setDeleting(true);
    try{await actions.onTrash(selectedJobs);setSelected(new Set());}
    catch(error){actions.onError((error as Error).message);}
    finally{pending.current=false;setDeleting(false);}
  };
  return <><div className="results-view-controls"><span className="results-caption">Recent creations</span><div className="results-selection-actions">
    {selectedJobs.length>0&&<span aria-live="polite">{selectedJobs.length} selected</span>}
    {eligible.length>0&&<button type="button" disabled={deleting} aria-label={allSelected?'Clear selection':'Select all creations'} onClick={()=>setSelected(allSelected?new Set():new Set(eligible.map(job=>job.id)))}>{allSelected?'Clear selection':'Select all'}</button>}
    {selectedJobs.length>0&&<><button className="delete-selected" type="button" disabled={deleting} onClick={()=>void remove()} title="Move selected creations to Trash">{deleting?<LoaderCircle size={14} className="spin"/>:<Trash2 size={14}/>} {deleting?'Deleting…':`Delete selected (${selectedJobs.length})`}</button>{!allSelected&&<button type="button" disabled={deleting} onClick={()=>setSelected(new Set())}>Clear selection</button>}</>}
    </div><div className="results-layout-actions"><button type="button" aria-label="Row layout" aria-pressed={layout==='rows'} onClick={()=>setLayout('rows')}><Rows3 size={15}/></button><button type="button" aria-label="Grid layout" aria-pressed={layout==='tiles'} onClick={()=>setLayout('tiles')}><LayoutGrid size={15}/></button></div></div>
    <div className={'results-grid results-'+layout}>{visible.map(job=><ResultCard key={job.id} job={job} onSelect={onSelect} selected={selected.has(job.id)} selectDisabled={deleting} onToggle={()=>toggle(job.id)} {...actions}/>)}</div>{loader}</>;
}

export function MediaResultPreview({kind,url,description,caption,children,onClose}:{kind:'video'|'image';url?:string;description?:string;caption?:string;children?:ReactNode;onClose:()=>void}) {
  return <div className="result-viewer" onClick={onClose}><section role="dialog" aria-modal="true" aria-label="Result preview" onClick={e=>e.stopPropagation()} onKeyDown={e=>{if(e.key==='Escape')onClose();}}>
    <header><div><strong>{kind==='video'?'Video':'Image'} preview</strong>{caption&&<span>{caption}</span>}</div><button aria-label="Close preview" autoFocus onClick={onClose}><X size={20}/></button></header>
    <div className="viewer-media">{kind==='video'?<video src={url} controls autoPlay playsInline/>:<img src={url} alt={description||'Generated image'}/>}</div>
    {children&&<footer>{children}</footer>}
  </section></div>;
}

export function ResultPreview({job,onClose}:{job:Job;onClose:()=>void}) {
  const video=job.type==='video';
  return <MediaResultPreview kind={video?'video':'image'} url={job.result?.url} description={job.payload.prompt}
    caption={imageModelLabel(job.payload.model)} onClose={onClose}>
    <p>{job.payload.prompt}</p><small>{video&&<>{job.result?.duration??job.payload.duration??'—'} s · {job.result?.fps??job.payload.fps??24} fps · {(job.result?.generate_audio??job.payload.generate_audio??true)?'With audio':'Silent'} · </>}Seed {job.payload.seed??'—'} · {job.metrics.processing_seconds??'—'} seconds processing · Saved locally</small>
  </MediaResultPreview>;
}
