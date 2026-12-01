import { useCallback, useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ArrowRight, Camera, Clapperboard, Download, Layers3, Plus, RefreshCw } from 'lucide-react';
import { api, Asset, download } from './api';
import { GenerationGraphic, GenerationActivity } from './GenerationMotion';
import { StudioTool, ToolSwitcher } from './ToolSwitcher';
import { GenerationResultsHeading } from './GenerationLayout';
import { StudioPageHeading } from './StudioPageHeading';
import { ReferenceLibrary } from './ReferenceLibrary';
import { MediaResultPreview } from './ResultGrid';
import './ComfyStudios.css';

export type ComfyStudio = 'camera'|'motion'|'scene';
export type MotionDraft = {engine?:string;task?:'animate'|'replace'};
export type WorkbenchActivity = GenerationActivity & {cancel:()=>void};
type Engine = {id:string;name:string;model:string;note:string;missing:string[];mode?:string};
type Config = {missing?:string[];engines?:Engine[];segmentation_missing?:string[];depth_missing?:string[];edit_missing?:string[]};
type Status = Record<ComfyStudio,{available:boolean;config?:Config;message?:string}>;
const studios = {
 camera:{title:'Camera angles',description:'Reframe an image with 96 viewpoints, editable camera controls and a shot list.',icon:Camera},
 motion:{title:'Motion Studio',description:'Swap characters, transfer movement or animate a dance to music.',icon:Clapperboard},
 scene:{title:'Scene Studio',description:'Extract objects, arrange layers in depth and generate from your composition.',icon:Layers3},
};

export function ComfyStudios({active,draft,assets,activity,onError,onAsset,onModels,onActivity,onToolChange}:{active:ComfyStudio|null;draft?:MotionDraft;assets:Asset[];activity:Partial<Record<ComfyStudio,WorkbenchActivity|null>>;onError:(message:string)=>void;onAsset:()=>void;onModels:()=>void;onActivity:(studio:ComfyStudio,value:WorkbenchActivity|null)=>void;onToolChange:(tool:StudioTool)=>void}) {
 const [opened,setOpened]=useState<ComfyStudio[]>([]);
 const [ready,setReady]=useState<ComfyStudio[]>([]);
 const [slots,setSlots]=useState<Partial<Record<ComfyStudio,{navigation:HTMLElement;project:HTMLElement;generation:HTMLElement;source:HTMLElement}>>>({});
 const [library,setLibrary]=useState<ComfyStudio|null>(null);
 const closeLibrary=useCallback(()=>setLibrary(null),[]);
 const [preview,setPreview]=useState<{studio:ComfyStudio;url:string;kind:'image'|'video'}|null>(null);
 const frames=useRef<Partial<Record<ComfyStudio,HTMLIFrameElement|null>>>({});
 const callbacks=useRef({onError,onAsset,onActivity});callbacks.current={onError,onAsset,onActivity};
 const post=(studio:ComfyStudio,type:string,data:Record<string,unknown>={})=>frames.current[studio]?.contentWindow?.postMessage({source:'creative-studio',type,...data},location.origin);
 useEffect(()=>{if(active)setOpened(current=>current.includes(active)?current:[...current,active]);setLibrary(null);setPreview(null);},[active]);
 useEffect(()=>{
  const listener=(event:MessageEvent)=>{
   const message=event.data;
   if(event.origin!==location.origin||message?.source!=='creative-workbench'||!(message.studio in studios)||event.source!==frames.current[message.studio as ComfyStudio]?.contentWindow)return;
   const studio=message.studio as ComfyStudio;
   if(message.type==='ready')setReady(current=>current.includes(studio)?current:[...current,studio]);
   if(message.type==='activity'){
    const value=message.activity;
    callbacks.current.onActivity(studio,value?{
     title:studios[studio].title,stage:[value.title,value.stage].filter(Boolean).join(' · '),
     progress:Number.isFinite(value.progress)?value.progress:null,canCancel:!!value.canCancel,
     cancel:()=>post(studio,'cancel'),
    }:null);
   }
   if(message.type==='error')callbacks.current.onError(String(message.message));
   if(message.type==='asset')callbacks.current.onAsset();
   if(message.type==='preview'&&(message.kind==='image'||message.kind==='video')){
    const url=URL.parse(String(message.url),location.origin);
    if(url?.origin===location.origin&&url.pathname==='/api/v1/workbenches/comfy/view')setPreview({studio,url:url.href,kind:message.kind});
   }
   if(message.type==='state')download(new Blob([JSON.stringify({format:'creative-studio.workbench',version:1,studio,state:message.state},null,2)],{type:'application/json'}),`${studio}-studio-project.json`);
  };
  window.addEventListener('message',listener);return()=>window.removeEventListener('message',listener);
 },[]);
 useEffect(()=>{for(const studio of ready)post(studio,'visibility',{visible:active===studio});if(active==='motion'&&ready.includes('motion')&&draft)post('motion','configure',{draft});},[active,ready,draft]);
 const importProject=async(file?:File)=>{
  if(!file||!active)return;
  try{
   if(activity[active])throw new Error('Wait for this workspace’s render to finish before opening a project.');
   if(file.size>8*1024*1024)throw new Error('Choose a project JSON smaller than 8 MB.');
   const project=JSON.parse(await file.text());
   const state=project.format==='orbit-scene'&&active==='scene'?project:project.format==='creative-studio.workbench'&&project.version===1&&project.studio===active?project.state:null;
   if(!state||typeof state!=='object'||Array.isArray(state))throw new Error('Choose a project exported from this workspace.');
   // Imported plans retain settings and media, but never automatically resume work.
   const restored={...state,active:null};
   localStorage.setItem(`orbit-${active==='camera'?'camera':active==='motion'?'motion':'scene'}-studio-v1`,JSON.stringify(restored));
   frames.current[active]?.contentWindow?.location.reload();
  }catch(error){onError((error as Error).message);}
 };
 const attachFrame=(studio:ComfyStudio)=>{
  const frame=frames.current[studio]?.contentDocument;
  const navigation=frame?.getElementById('studio-navigation');
  const project=frame?.getElementById('studio-project-controls');
  const generation=frame?.getElementById('studio-generation');
  const source=frame?.getElementById('studio-source-controls');
  setSlots(current=>({...current,[studio]:navigation&&project&&generation&&source?{navigation,project,generation,source}:undefined}));
  post(studio,'visibility',{visible:active===studio});
  if(studio==='motion'&&draft)post(studio,'configure',{draft});
 };
 const mounts=active?slots[active]:undefined;
 const currentActivity=active?activity[active]:null;
 return <section className="comfy-studios" hidden={!active}>
  {opened.map(studio=><div hidden={active!==studio} key={studio} className="comfy-studio-frame"><iframe ref={element=>{frames.current[studio]=element;}} src={`/api/v1/workbenches/page/${studio}`} title={studios[studio].title} onLoad={()=>attachFrame(studio)}/></div>)}
  {active&&mounts&&<>
   {createPortal(<ToolSwitcher key={active} tool={active} onChange={onToolChange}/>,mounts.navigation)}
   {createPortal(<button type="button" className="reference-library-add" title="Add from image library" aria-label="Open source image library" aria-haspopup="dialog" aria-expanded={library===active} disabled={!ready.includes(active)||!!currentActivity} onClick={()=>setLibrary(active)}><Plus size={16}/></button>,mounts.source)}
   {createPortal(<details className="workbench-project"><summary>Project</summary>
    <div className="workbench-project-actions"><button type="button" onClick={onModels}>Models <ArrowRight size={13}/></button><button type="button" disabled={!!currentActivity} onClick={()=>frames.current[active]?.contentWindow?.location.reload()}><RefreshCw size={13}/> Reconnect</button><label className="button">Open project<input type="file" hidden accept="application/json,.json" disabled={!!currentActivity} onChange={event=>{void importProject(event.target.files?.[0]);event.target.value='';}}/></label><button type="button" disabled={!ready.includes(active)} onClick={()=>post(active,'export-state')}><Download size={13}/> Save project</button></div>
   </details>,mounts.project)}
   {createPortal(<><GenerationResultsHeading title="Preview and results"/>{currentActivity&&<div className="live-generation"><GenerationGraphic activity={currentActivity} onCancel={currentActivity.cancel}/></div>}</>,mounts.generation)}
   {library===active&&<ReferenceLibrary label="Source image" assets={assets} onClose={closeLibrary} onChoose={asset=>{post(active,'source',{assetId:asset.id});closeLibrary();}}/>}
   {preview?.studio===active&&createPortal(<MediaResultPreview kind={preview.kind} url={preview.url} caption={studios[active].title} onClose={()=>setPreview(null)}/>,document.body)}
  </>}
 </section>;
}

export function ComfyModels({onOpen,onError}:{onOpen:(studio:ComfyStudio,draft?:MotionDraft)=>void;onError:(message:string)=>void}) {
 const [status,setStatus]=useState<Status>();const [loading,setLoading]=useState(false);
 const errors=useRef(onError);errors.current=onError;
 const refresh=async()=>{setLoading(true);try{setStatus(await api<Status>('/workbenches/status'));}catch(error){errors.current((error as Error).message);}finally{setLoading(false);}};
 useEffect(()=>{void refresh();},[]);
 const cards:{id:string;name:string;studio:ComfyStudio;description:string;missing?:string[];engine?:string}[]=[
  {id:'camera',name:'Qwen Image Edit 2511 · Camera',studio:'camera' as const,description:'96 camera poses, Lightning / Quality profiles and sequential shot lists.',missing:status?.camera.config?.missing},
  ...(status?.motion.config?.engines?.length?status.motion.config.engines.filter(engine=>engine.mode!=='generate'&&engine.id!=='fasth3').map(engine=>({id:engine.id,name:engine.name,studio:'motion' as const,description:engine.note,missing:engine.missing,engine:engine.id})):[{id:'motion',name:'Motion engines',studio:'motion' as const,description:'SCAIL-2, Wan 2.2 Animate, Wan Animate 2 and Wan-Dancer. Connect ComfyUI to read their installed-file status.'}]),
  ...(['segmentation','depth','edit'] as const).map(kind=>({id:kind,name:kind==='segmentation'?'SAM3 · Object extraction':kind==='depth'?'Marigold V2 · Depth':'Qwen Edit · Scene composition',studio:'scene' as const,description:kind==='segmentation'?'Point selection, category masks and editable object layers.':kind==='depth'?'Estimate relative depth and place extracted layers.':'Repair the background and generate from the arranged layout.',missing:status?.scene.config?.[`${kind}_missing`]})),
 ];
 return <div className="comfy-models"><StudioPageHeading icon={Clapperboard} title="Camera, motion & scene models" description="Reuse the models already installed in ComfyUI." actions={<button type="button" disabled={loading} onClick={()=>void refresh()}><RefreshCw size={14} className={loading?'spin':''}/> Refresh</button>}/>
  {(['camera','motion','scene'] as const).filter(studio=>status&&!status[studio].available).map(studio=><p className="notice" key={studio}>{studios[studio].title}: {status![studio].message}</p>)}
  <div className="model-catalog compact">{cards.map(card=>{const available=!!status?.[card.studio].available;const installed=available&&card.missing?.length===0;return <article key={card.id} className={'model-tile '+(installed?'installed':'')}><header><span className="catalog-icon">{card.studio==='motion'?<Clapperboard size={16}/>:card.studio==='camera'?<Camera size={16}/>:<Layers3 size={16}/>}</span><span className="state-badge">{!status?'Checking…':!available?'Disconnected':installed?'Installed':'Missing files'}</span></header><h2>{card.name}</h2><p className="model-tile-tag">{card.description}</p>{!!card.missing?.length&&<details className="model-files"><summary>{card.missing.length} required files missing</summary><div className="component-list">{card.missing.map(name=><div key={name}><strong>{name.replaceAll('\\','/').split('/').at(-1)}</strong></div>)}</div></details>}<button type="button" onClick={()=>onOpen(card.studio,'engine' in card?{engine:card.engine}:undefined)}>Open {studios[card.studio].title} <ArrowRight size={13}/></button></article>;})}</div>
 </div>;
}
