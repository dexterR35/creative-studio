import { localControls } from './access';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Activity, ArrowRight, Box, Check, ChevronRight, CircleHelp, Cpu, Download, FolderOpen, Gauge, Image, Images, LayoutDashboard, Layers, LoaderCircle, Palette, Plus, RefreshCw, Settings2, Sparkles, SquarePen, WandSparkles, X } from 'lucide-react';
import { api, Asset, Campaign, download, GenerationParams, GPU, Job, json, makeDocument, makeLayer, Model, Preset, StudioDocument, uid, upload } from './api';
const Editor = React.lazy(() => import('./Editor').then(module => ({ default: module.Editor }))); 
import { useEditor } from './editor-store';
import './styles.css';
import './magnific.css';
import './neutral-theme.css';
import { ModelManager } from './ModelManager';
import { VideoStudio } from './VideoStudio';
import { Video, Maximize2, Trash2, RotateCcw } from 'lucide-react';
import { ImageStudio } from './ImageStudio';
import { UpscaleStudio } from './UpscaleStudio';
import { ActivityBar, jobActivity } from './GenerationMotion';
import './studio-workspaces.css';
import { imageModelDefaults, imageModelLabel } from './image-models';
import { HomePage } from './HomePage';
import { AnalyticsPage } from './AnalyticsPage';
import { Home as HomeIcon } from 'lucide-react';
import { TrashPage, type Removed } from './TrashPage';
import { ProgressiveGrid, thumb } from './lazy';
import './refined.css';
import './workspace-shell.css';
import { PanelLeftClose, PanelLeftOpen } from 'lucide-react';
import { StudioTool } from './ToolSwitcher';
import { StudioWorkspace } from './StudioWorkspace';
import { standaloneWorkspaces, studioWorkspaces, StudioWorkspaceName, PlannedModel } from './studio-catalog';
import './colors.css';
import './accent-theme.css';
import { FeatureNavigation } from './FeatureNavigation';
import { FeatureWorkspace, FeatureVideoSettings } from './FeatureWorkspace';
import { FeatureGroup, StudioFeature, featureFor, toolFeatures } from './studio-features';
import { StudioCatalogContext } from './StudioCatalogContext';
import { StudioPageHeading } from './StudioPageHeading';
import { ComfyStudios, type ComfyStudio, type MotionDraft, type WorkbenchActivity } from './ComfyStudios';
import { Camera, Clapperboard, Eraser, Layers3 } from 'lucide-react';

export type Page = 'Camera Angles'|'Motion Studio'|'Scene Studio'|StudioWorkspaceName|'Image Upscaler'|'Remove background'|'Trash'|'Video Generator'|'Home'|'Analytics'|'Image Generator'|'Image Editor'|'Asset Library'|'Style & Character'|'Campaign Studio'|'Model Manager';
const navigation = [{name:'Home',icon:HomeIcon},{name:'Image Generator',icon:WandSparkles},{name:'Image Editor',icon:Layers},{name:'Image Upscaler',icon:Maximize2},{name:'Remove background',icon:Eraser},{name:'Video Generator',icon:Video},{name:'Camera Angles',icon:Camera},{name:'Motion Studio',icon:Clapperboard},{name:'Scene Studio',icon:Layers3},...standaloneWorkspaces.map(({page,icon})=>({name:page,icon})),{name:'Asset Library',icon:Images},{name:'Style & Character',icon:Palette},{name:'Campaign Studio',icon:FolderOpen}] as const;
const styles = [{name:'Photography',prompt:'natural light, realistic textures, thoughtful composition, editorial photography'}, {name:'Illustration',prompt:'expressive illustration, rich colors, clean shapes, detailed visual storytelling'}, {name:'Product',prompt:'refined product photography, seamless background, soft studio lighting, crisp material detail'}, {name:'Cinematic',prompt:'cinematic composition, atmospheric lighting, subtle film grain, rich depth'}];
const initialParams: GenerationParams = {prompt:'A cozy contemporary reading room with a large window overlooking a lush garden, warm afternoon sunlight, natural wood and linen textures, editorial interior photography',negative_prompt:'',model:'flux3-klein',width:1024,height:1024,...imageModelDefaults('flux3-klein'),seed:-1};

function App() {
  const pageContent=useRef<HTMLDivElement>(null);
  const [sidebarExpanded,setSidebarExpanded]=useState(()=>{try{return localStorage.getItem('creative-studio.sidebar')!=='collapsed';}catch{return true;}});
  useEffect(()=>{try{localStorage.setItem('creative-studio.sidebar',sidebarExpanded?'expanded':'collapsed');}catch{}},[sidebarExpanded]);
  const [page, setPage] = useState<Page>(()=>({'#camera':'Camera Angles','#motion':'Motion Studio','#scene':'Scene Studio'} as Record<string,Page>)[location.hash]||'Home'); const [connected,setConnected]=useState(false); const [error,setError]=useState('');
  const [modelView,setModelView]=useState<'available'|'future'|'connected'>('available');
  const [videoDraft,setVideoDraft]=useState<string>();
  const [motionDraft,setMotionDraft]=useState<MotionDraft>();
  const [workbenchActivity,setWorkbenchActivity]=useState<Partial<Record<ComfyStudio,WorkbenchActivity|null>>>({});
  const runningWorkbench=(Object.keys(workbenchActivity) as ComfyStudio[]).find(studio=>workbenchActivity[studio]);
  const comfyStudio:ComfyStudio|null=page==='Camera Angles'?'camera':page==='Motion Studio'?'motion':page==='Scene Studio'?'scene':null;
  useEffect(()=>{history.replaceState(null,'',location.pathname+location.search+(comfyStudio?'#'+comfyStudio:''));},[comfyStudio]);
  const [videoStart,setVideoStart]=useState<FeatureVideoSettings>();
  const [selectedFeature,setSelectedFeature]=useState<StudioFeature|null>(null);
  const [selectedCatalogModel,setSelectedCatalogModel]=useState<string>();
  const [jobs,setJobs]=useState<Job[]>([]); const [assets,setAssets]=useState<Asset[]>([]); const [docs,setDocs]=useState<StudioDocument[]>([]); const [models,setModels]=useState<Model[]>([]); const [gpu,setGPU]=useState<GPU|null>(null); const [campaigns,setCampaigns]=useState<Campaign[]>([]); const [presets,setPresets]=useState<Preset[]>([]);
  const [params,setParams]=useState<GenerationParams>(()=>{
    let draft=initialParams;
    try {
      const saved=JSON.parse(localStorage.getItem('creative-studio.image-draft')||'null');
      if(saved&&localStorage.getItem('creative-studio.flux3-default')!=='1'){
        localStorage.setItem('creative-studio.flux3-default','1');
        Object.assign(saved,{model:'flux3-klein',...imageModelDefaults('flux3-klein')});
      }
      if(saved&&typeof saved.prompt==='string'&&['qwen21','qwen21-full','flux3-klein','flux3-klein-base','z-image-turbo','moss-image'].includes(saved.model)&&['width','height','steps','guidance','seed'].every(k=>Number.isFinite(saved[k])))draft={...initialParams,...saved};
      // Apply the corrected FLUX defaults once; later custom settings still survive reloads.
      if(localStorage.getItem('creative-studio.flux3-settings-v1')!=='1'){
        if(draft.model==='flux3-klein'||draft.model==='flux3-klein-base')draft={...draft,...imageModelDefaults(draft.model)};
        localStorage.setItem('creative-studio.flux3-settings-v1','1');
      }
    }catch{}
    return draft;
  }); const [busy,setBusy]=useState(false); const [showNew,setShowNew]=useState(false); const [newName,setNewName]=useState('Untitled composition'); const [newSize,setNewSize]=useState('1024x1024'); const [focusJob,setFocusJob]=useState<string|null>(null); const [presetName,setPresetName]=useState(''); const [presetPrompt,setPresetPrompt]=useState(''); const [presetKind,setPresetKind]=useState<'style'|'character'>('style'); const [campaignName,setCampaignName]=useState('');
  const [upscaleSource,setUpscaleSource]=useState<Asset|null>(null); const [trash,setTrash]=useState<{jobs:Job[];assets:Asset[]}>({jobs:[],assets:[]}); const [undoDelete,setUndoDelete]=useState<{kind:'jobs'|'assets';id:string}[]|null>(null);
  const safe = async (fn: () => Promise<unknown>) => { try { return await fn(); } catch(e) { setError((e as Error).message); } };
  const refresh=useCallback(async()=>{ const [j,a,d,m,c,p,t]=await Promise.all([api<Job[]>('/jobs'),api<Asset[]>('/assets'),api<StudioDocument[]>('/documents'),api<Model[]>('/models'),api<Campaign[]>('/campaigns'),api<Preset[]>('/presets'),api<{jobs:Job[];assets:Asset[]}>('/trash')]);setJobs(j);setAssets(a);setDocs(d);setModels(m);setCampaigns(c);setPresets(p);setTrash(t);setConnected(true);},[]);
  useEffect(()=>{let active=true; const poll=()=>{if(active)void refresh().catch(()=>setConnected(false));};poll();const timer=setInterval(poll,2500); const hardware=()=>{if(!localControls)return;void api<GPU>('/system/gpu').then(g=>{if(active)setGPU(g);}).catch(()=>{});};hardware();const gpuTimer=setInterval(hardware,6000);return()=>{active=false;clearInterval(timer);clearInterval(gpuTimer);};},[refresh]);
  useEffect(()=>{window.scrollTo(0,0);pageContent.current?.scrollTo(0,0);},[page,selectedFeature?.id]);
  useEffect(()=>{try{localStorage.setItem('creative-studio.image-draft',JSON.stringify(params));}catch{}},[params]);
  useEffect(()=>{if(!focusJob)return;const socket=new WebSocket(`${location.protocol==='https:'?'wss':'ws'}://${location.host}/ws/jobs/${focusJob}`);socket.onmessage=e=>{const job=JSON.parse(e.data) as Job;setJobs(old=>[job,...old.filter(x=>x.id!==job.id)]);if(['completed','failed','cancelled'].includes(job.status))void refresh().catch(()=>{});};return()=>socket.close();},[focusJob]);
  const active=jobs.filter(j=>['queued','running','cancelling'].includes(j.status)); const results=jobs.filter(j=>j.type==='generation'&&j.status==='completed'); const selectedJob=jobs.find(j=>j.id===focusJob)||results[0];
  const switchPage=(value:Page)=>{setError('');setSelectedCatalogModel(undefined);setSelectedFeature(value==='Remove background'?featureFor('remove-bg')!:value==='Depth & Geometry'?featureFor('depth-map')!:value==='Relight Studio'?featureFor('relight')!:null);setPage(value);};
  const openComfyStudio=(studio:ComfyStudio,draft?:MotionDraft)=>{if(studio==='motion')setMotionDraft(draft);switchPage(studio==='camera'?'Camera Angles':studio==='scene'?'Scene Studio':'Motion Studio');};
  const featurePage=(feature:StudioFeature):Page=>feature.group==='Audio'?'Audio Studio':feature.group==='Video'?'Video Tools':feature.id==='remove-bg'?'Remove background':feature.id==='relight'?'Relight Studio':feature.id==='depth-map'?'Depth & Geometry':'Image Generator';
  const selectFeature=(feature:StudioFeature)=>{setError('');setSelectedCatalogModel(undefined);if(feature.workbench){openComfyStudio(feature.workbench,{engine:feature.engine,task:feature.task});return;}if(feature.mode==='video'){setVideoStart({model:feature.id==='video'?'ltx25':'h3'});setVideoDraft(undefined);switchPage('Video Generator');return;}setSelectedFeature(feature);setPage(featurePage(feature));};
  const openCatalogModel=(model:PlannedModel,group?:FeatureGroup)=>{if(model.id==='scail2'||model.id==='wan-animate2'){openComfyStudio('motion',{engine:model.id==='scail2'?'scail2':'animate2'});return;}const matches=toolFeatures.filter(feature=>feature.model===model.id||!!model.family&&feature.modelFamily===model.family);const feature=matches.find(item=>item.group===group)||matches[0];setError('');setSelectedCatalogModel(model.id);setSelectedFeature(feature||null);setPage(feature?featurePage(feature):studioWorkspaces.find(workspace=>workspace.id===model.workspace)!.page);};
  const navJobCount=(name:Page)=>active.filter(job=>({generation:'Image Generator',video:'Video Generator',editing:'Image Editor',background:'Image Editor',upscale:'Image Upscaler'} as Record<string,string>)[job.type]===name).length;
  const selectTool=(tool:StudioTool)=>{
    if(tool==='camera'||tool==='motion'||tool==='scene'){openComfyStudio(tool);return;}
    switchPage(({generate:'Image Generator',upscale:'Image Upscaler','remove-bg':'Remove background',edit:'Image Editor',video:'Video Generator',styles:'Style & Character',library:'Asset Library','image-3d':'Image to 3D',cinema:'Cinema Studio'} as const)[tool]);
  };
  const activeJob=active.find(job=>job.status==='running')||active[0];
  const activityStudio=comfyStudio&&workbenchActivity[comfyStudio]?comfyStudio:activeJob?.status!=='running'?runningWorkbench:undefined;
  const activeWorkbench=activityStudio?workbenchActivity[activityStudio]:null;
  const openJob=(job:Job)=>{
    if(job.type==='upscale'){
      const id=(job.payload as unknown as {asset_id:string}).asset_id;
      setUpscaleSource(assets.find(asset=>asset.id===id)||null);
      switchPage('Image Upscaler');
    }else if(job.type==='install'||job.type==='unload')switchPage('Model Manager');
    else if(job.type==='video')switchPage('Video Generator');
    else if(job.type==='editing'||job.type==='background')switchPage('Image Editor');
    else{setFocusJob(job.id);switchPage('Image Generator');}
  };
  const openDoc=async(doc:StudioDocument)=>{const fresh=await api<StudioDocument>('/documents/'+doc.id);useEditor.getState().load(fresh);switchPage('Image Editor');};
  const openAsset=async(asset:Asset)=>{const layer=makeLayer('image',{name:asset.name,asset_id:asset.id,width:asset.width,height:asset.height});const doc=await api<StudioDocument>('/documents',json('POST',makeDocument({name:asset.name,width:asset.width,height:asset.height,layers:[layer],generation_id:asset.generation_id})));useEditor.getState().load(doc);switchPage('Image Editor');await refresh();};
  const createDoc=async()=>{const [width,height]=newSize.split('x').map(Number);const doc=await api<StudioDocument>('/documents',json('POST',makeDocument({name:newName||'Untitled composition',width,height})));setShowNew(false);useEditor.getState().load(doc);switchPage('Image Editor');await refresh();};
  const importProject=async(file?:File)=>{if(!file)return;const form=new FormData();form.append('file',file);const doc=await api<StudioDocument>('/documents/import',{method:'POST',body:form});useEditor.getState().load(doc);switchPage('Image Editor');await refresh();};
  const generate=async(override?:GenerationParams)=>{setBusy(true);try{const source=override||params;const request=source.model==='moss-image'?source:{...source,moss:undefined};const job=await api<Job>('/generations',json('POST',request));setFocusJob(job.id);await refresh();}finally{setBusy(false);}};
  const downloadAsset=async(asset:Asset)=>{const response=await fetch(asset.url);if(!response.ok)throw new Error('Download failed');download(await response.blob(),asset.name.slice(0,70)+'.png');};
  const openUpscaler=(asset:Asset)=>{setUpscaleSource(asset);switchPage('Image Upscaler');};
  const deleteResults=async(selected:Job[])=>{
    const removed:{kind:'jobs';id:string}[]=[];const failures:string[]=[];
    for(const job of selected){try{await api('/jobs/'+job.id,json('DELETE'));removed.push({kind:'jobs',id:job.id});}catch(error){failures.push((error as Error).message);}}
    if(removed.length){setUndoDelete(removed);setFocusJob(current=>removed.some(item=>item.id===current)?null:current);}
    await refresh();
    if(failures.length)throw new Error(`${removed.length} moved to Trash. ${failures.length} could not be deleted: ${failures[0]}`);
  };
  const undoTrash=async()=>{if(!undoDelete)return;for(const item of undoDelete)await api('/'+item.kind+'/'+item.id+'/restore',json('POST'));setUndoDelete(null);await refresh();};
  const deleteAsset=async(asset:Asset)=>{await api('/assets/'+asset.id,json('DELETE'));setUndoDelete([{kind:'assets',id:asset.id}]);await refresh();};
  const restore=async(kind:'jobs'|'assets',id:string)=>{await api('/'+kind+'/'+id+'/restore',json('POST'));setUndoDelete(null);await refresh();};
  const cancelJob=async(job:Job)=>{await api('/jobs/'+job.id+'/cancel',json('POST'));await refresh();};
  const resultActions={assets,onEdit:(asset:Asset)=>void safe(()=>openAsset(asset)),onUpscale:openUpscaler,onTrash:deleteResults,onError:setError,onCancel:(job:Job)=>void safe(()=>cancelJob(job)),onReuse:(job:Job)=>{setParams({...job.payload});switchPage('Image Generator');}};
  const assetCard=(asset:Asset)=><article className="asset-card" key={asset.id}><button className="asset-preview" onClick={()=>void safe(()=>openAsset(asset))}><img src={thumb(asset.url)} alt={asset.name} loading="lazy" decoding="async"/><span>Open in Editor <ArrowRight size={16}/></span></button><div className="asset-info"><div><strong>{asset.name}</strong><small>{asset.width} × {asset.height} · PNG</small></div></div><div className="result-actions library-actions"><button onClick={()=>void safe(()=>openAsset(asset))}><Layers size={14}/> Edit</button><button onClick={()=>openUpscaler(asset)}><Maximize2 size={14}/> Upscale</button><button title="Download image" onClick={()=>void safe(()=>downloadAsset(asset))}><Download size={14}/></button><button className="result-trash" title="Move image to Trash" onClick={()=>void safe(()=>deleteAsset(asset))}><Trash2 size={14}/></button></div></article>;
  const newButton=<button className="primary" onClick={()=>setShowNew(true)}><Plus size={16}/> New project</button>;
  return <StudioCatalogContext.Provider value={{openModel:openCatalogModel,openTool:selectFeature}}><div className={"app-shell "+(sidebarExpanded?"sidebar-expanded ":"sidebar-collapsed ")+(active.length?"is-generating":"")}><aside className="sidebar"><div className="sidebar-brand-row"><button className="brand" aria-label="creativestudio home" onClick={()=>switchPage('Home')}><span className="brand-mark"><Sparkles size={16} strokeWidth={1.8}/></span><span>creativestudio</span></button><button className="sidebar-toggle" aria-label={sidebarExpanded?"Collapse navigation":"Expand navigation"} aria-expanded={sidebarExpanded} title={sidebarExpanded?"Collapse navigation":"Expand navigation"} onClick={()=>setSidebarExpanded(!sidebarExpanded)}>{sidebarExpanded?<PanelLeftClose size={16}/>:<PanelLeftOpen size={16}/>}</button></div><div className="workspace-label">WORKSPACE <span>{localControls?'LOCAL':'STUDIO'}</span></div><nav>{navigation.slice(0,6).map(({name,icon:Icon})=><button key={name} title={name} aria-label={name} className={'nav-item'+(page===name&&(!selectedFeature||name==='Remove background')?' active':'')} onClick={()=>switchPage(name)}><Icon size={19}/><span>{name}</span>{navJobCount(name)>0&&<b>{navJobCount(name)}</b>}</button>)}<FeatureNavigation selected={selectedFeature} onSelect={selectFeature}/>{navigation.slice(6).map(({name,icon:Icon})=><button key={name} title={name} aria-label={name} className={'nav-item'+(page===name&&!selectedFeature?' active':'')+(['Asset Library'].includes(name)?' nav-section-start':'')} onClick={()=>switchPage(name)}><Icon size={19}/><span>{name}</span></button>)}</nav><div className="sidebar-bottom"><button title="Models" aria-label="Models" className={page==='Model Manager'?'nav-item active':'nav-item'} onClick={()=>switchPage('Model Manager')}><Cpu size={18}/><span>Models</span></button><button title="Trash" aria-label="Trash" className={page==='Trash'?'nav-item active':'nav-item'} onClick={()=>switchPage('Trash')}><Trash2 size={18}/><span>Trash</span></button><button title="Analytics" aria-label="Analytics" className={page==='Analytics'?'nav-item active':'nav-item'} onClick={()=>switchPage('Analytics')}><Gauge size={18}/><span>Analytics</span></button><div className="local-footer"><span className={connected?'dot':'dot offline'}/>{connected?(localControls?'Running on your machine':'Connected to Studio'):'Studio disconnected'}<span>v0.1</span></div></div></aside>
  <main><header className={'topbar'+(activeJob||activeWorkbench?' has-activity':'')}>
    {activeWorkbench&&activityStudio?<ActivityBar activity={activeWorkbench} onOpen={()=>openComfyStudio(activityStudio)} onCancel={activeWorkbench.cancel}/>
    :activeJob&&<ActivityBar activity={jobActivity(activeJob)} count={active.length} onOpen={()=>openJob(activeJob)} onCancel={()=>void safe(()=>cancelJob(activeJob))}/>}
    <div className="row"><span className="privacy"><span className="dot"/> {localControls?'Local & private':'Private connection'}</span><button className="icon-button" title="View project documentation" onClick={()=>switchPage('Model Manager')}><CircleHelp size={18}/></button><span className="avatar">D</span></div></header>

  {undoDelete&&<div className="undo-toast" role="status"><Trash2 size={16}/><span>{undoDelete.length===1?'Moved to Trash':`${undoDelete.length} creations moved to Trash`}</span><button onClick={()=>void safe(undoTrash)}><RotateCcw size={13}/> Undo</button><button aria-label="Dismiss undo" onClick={()=>setUndoDelete(null)}><X size={14}/></button></div>}
  {error&&<div role="alert" className="error-banner"><span>{error}</span><button aria-label="Dismiss error" onClick={()=>setError('')}><X size={16}/></button></div>}
  {!connected&&<div className="connection-banner">{localControls?'Connecting to the local studio service… Run Start Studio.cmd if the service is stopped.':'Connecting to Studio… Contact the owner if the service is unavailable.'}</div>}
  <ComfyStudios active={comfyStudio} draft={motionDraft} assets={assets} activity={workbenchActivity} onToolChange={selectTool} onActivity={(studio,value)=>setWorkbenchActivity(current=>({...current,[studio]:value}))} onError={setError} onAsset={()=>void refresh().catch(()=>{})} onModels={()=>{setModelView('connected');switchPage('Model Manager');}}/>
  {page==='Image Editor'&&!selectedFeature?<div className="page-content generator-page generation-host"><React.Suspense fallback={<div className="empty">Loading editor…</div>}><Editor onToolChange={selectTool} assets={assets} models={models} onError={setError} onChanged={()=>void refresh().catch(()=>{})}/></React.Suspense></div>:<div ref={pageContent} style={comfyStudio?{display:'none'}:undefined} className={"page-content "+((!!selectedFeature||["Image Generator","Video Generator","Image Upscaler"].includes(page)||studioWorkspaces.some(workspace=>workspace.page===page))?"generator-page generation-host":"")}>
  {selectedFeature?<FeatureWorkspace key={selectedFeature.id+':'+(selectedCatalogModel||'')} feature={selectedFeature} onToolChange={selectTool} initialModelId={selectedCatalogModel} models={models} assets={assets} onError={setError} onModels={()=>{setModelView('future');switchPage('Model Manager');}} onUseImage={(prompt,refs,model,settings)=>{setParams(current=>({...current,prompt,reference_ids:refs,model,...imageModelDefaults(model),...settings}));switchPage('Image Generator');}} onUseVideo={(prompt,settings)=>{setVideoDraft(prompt);setVideoStart(settings);switchPage('Video Generator');}} onEditor={openAsset} onUpscale={openUpscaler}/>:<>
  {page==='Home'&&<HomePage docs={docs} assets={assets} go={switchPage} onNew={()=>setShowNew(true)} openDoc={doc=>void safe(()=>openDoc(doc))} openAsset={asset=>void safe(()=>openAsset(asset))} importProject={file=>void safe(()=>importProject(file))} onPrompt={prompt=>{setParams({...params,prompt});switchPage('Image Generator');}}/>}
  {page==='Analytics'&&<AnalyticsPage jobs={jobs} assets={assets} docs={docs} models={models} gpu={gpu}/>}
  {studioWorkspaces.filter(workspace=>workspace.page===page).map(workspace=><StudioWorkspace key={workspace.id+':'+(selectedCatalogModel||'')} workspace={workspace} onToolChange={selectTool} initialModelId={selectedCatalogModel} models={models} onModels={()=>{setModelView('future');switchPage('Model Manager');}} onError={setError} onUseVideo={prompt=>{setVideoDraft(prompt);setVideoStart(undefined);switchPage('Video Generator');}} onUseImage={prompt=>{setParams(current=>({...current,prompt}));switchPage('Image Generator');}}/>)}
  {page==='Image Generator'&&<ImageStudio jobs={jobs} models={models} presets={presets} params={params} setParams={setParams} busy={busy} connected={connected} styles={styles} onGenerate={(override?:GenerationParams)=>safe(()=>generate(override))} onModels={()=>switchPage('Model Manager')} onToolChange={selectTool} focusId={focusJob} {...resultActions}/>}
  {page==='Image Upscaler'&&<UpscaleStudio jobs={jobs} models={models} source={upscaleSource} onSource={setUpscaleSource} onRefresh={refresh} onModels={()=>switchPage('Model Manager')} onToolChange={selectTool} {...resultActions}/>}
  {page==='Video Generator'&&<VideoStudio initialPrompt={videoDraft} initialSettings={videoStart} onToolChange={selectTool} jobs={jobs} models={models} onRefresh={refresh} onModels={()=>switchPage('Model Manager')} {...resultActions}/>}
  {page==='Trash'&&<TrashPage trash={trash} onRestore={(kind,id)=>void safe(()=>restore(kind,id))} onEmpty={async()=>await safe(async()=>{const result=await api<Removed>('/trash',json('DELETE'));setUndoDelete(null);
    const deleted=new Set(result.asset_ids||[]);const deletedJobs=new Set(result.job_ids||[]);
    setUpscaleSource(source=>source&&deleted.has(source.id)?null:source);
    setParams(current=>({...current,reference_ids:current.reference_ids?.filter(id=>!deleted.has(id))}));
    setFocusJob(current=>current&&deletedJobs.has(current)?null:current);
    const editor=useEditor.getState();
    if(editor.document){const doc=structuredClone(editor.document);doc.layers=doc.layers.filter(layer=>!layer.asset_id||!deleted.has(layer.asset_id)).map(layer=>layer.mask_id&&deleted.has(layer.mask_id)?{...layer,mask_id:null}:layer);if(doc.generation_id&&deletedJobs.has(doc.generation_id))doc.generation_id=null;editor.load(doc);}
    await refresh();return result;}) as Removed|undefined}/>}
  {page==='Asset Library'&&<><div className="page-heading"><div><div className="eyebrow">COLLECT. COMBINE. CREATE.</div><h1>Your asset library</h1><p>Originals and generated visuals, ready for your next composition.</p></div><label className="button primary"><Plus size={16}/> Import image<input hidden type="file" accept="image/png,image/jpeg,image/webp,image/tiff" onChange={e=>void safe(async()=>{const file=e.target.files?.[0];if(file){await upload(file,file.name);await refresh();}})}/></label></div><div className="section-title"><h2>All assets <span>{assets.length}</span></h2><span className="muted small">Stored locally · PNG originals</span></div>{assets.length?<ProgressiveGrid className="asset-grid library-grid" items={assets} render={assetCard}/>:<div className="empty"><Images size={45}/><h2>Make room for your next idea</h2><p>Import an image or create one in the Image Generator.</p></div>}</>}
  {page==='Style & Character'&&<div className="collection-studio preset-studio"><StudioPageHeading icon={Palette} title="Style & Character Studio" description="Keep reusable style directions and fictional character descriptions."/><div className="split-layout"><section className="panel padded"><h2>Create a prompt preset</h2><form onSubmit={e=>{e.preventDefault();void safe(async()=>{await api('/presets',json('POST',{id:uid(),name:presetName,kind:presetKind,prompt:presetPrompt,notes:''}));setPresetName('');setPresetPrompt('');await refresh();});}}><label>Name<input required maxLength={150} value={presetName} onChange={e=>setPresetName(e.target.value)} placeholder="Soft editorial photography"/></label><label>Type<select value={presetKind} onChange={e=>setPresetKind(e.target.value as 'style'|'character')}><option value="style">Visual style</option><option value="character">Fictional character</option></select></label><label>Prompt direction<textarea required value={presetPrompt} onChange={e=>setPresetPrompt(e.target.value)} rows={6} placeholder="Describe the look, lighting, materials, or character…"/></label><button className="primary"><Plus size={16}/> Save preset</button></form><div className="notice">These are reusable prompts. Dataset captioning, identity adapters, and LoRA training are planned for Phase 5.</div></section><section><h2>Saved directions <span className="muted">{presets.length}</span></h2>{presets.map(p=><article className="panel padded preset-card" key={p.id}><div className="row between"><span className="pill">{p.kind}</span><button title="Delete preset" onClick={()=>void safe(async()=>{await api('/presets/'+p.id,json('DELETE'));await refresh();})}><X size={15}/></button></div><h3>{p.name}</h3><p>{p.prompt}</p><button onClick={()=>{setParams({...params,prompt:params.prompt+', '+p.prompt});switchPage('Image Generator');}}>Use in generator <ArrowRight size={14}/></button></article>)}{!presets.length&&<div className="empty"><Palette size={35}/><p>Your saved creative directions will appear here.</p></div>}</section></div></div>}
  {page==='Campaign Studio'&&<div className="collection-studio campaign-studio"><StudioPageHeading icon={FolderOpen} title="Campaign Studio" description="Organize editable documents into a campaign and create format variants." actions={newButton}/><form className="panel padded inline-form" onSubmit={e=>{e.preventDefault();void safe(async()=>{await api('/campaigns',json('POST',{id:uid(),name:campaignName,description:'',document_ids:[]}));setCampaignName('');await refresh();});}}><input aria-label="Campaign name" required placeholder="New campaign name" maxLength={150} value={campaignName} onChange={e=>setCampaignName(e.target.value)}/><button className="primary"><Plus size={16}/> Create campaign</button></form><div className="campaign-grid">{campaigns.map(c=><article className="panel padded" key={c.id}><span className="eyebrow">CAMPAIGN</span><h2>{c.name}</h2><p className="muted">{c.document_ids.length} editable compositions</p>{c.document_ids.map(id=>{const d=docs.find(x=>x.id===id);return d?<div className="campaign-document" key={id}><button onClick={()=>void safe(()=>openDoc(d))}><Layers size={16}/>{d.name}<small>{d.width} × {d.height}</small></button><button title="Create mobile variant" onClick={()=>void safe(async()=>{const next=structuredClone(d);next.id=uid();next.name+=' · Mobile';next.width=768;next.height=1344;const factor=Math.min(next.width/d.width,next.height/d.height);next.layers.forEach(l=>{l.transform.x*=factor;l.transform.y*=factor;l.transform.scale_x*=factor;l.transform.scale_y*=factor;});const copy=await api<StudioDocument>('/documents',json('POST',next));await api('/campaigns',json('POST',{...c,document_ids:[...c.document_ids,copy.id]}));await refresh();})}><CopyIcon/></button></div>:null;})}<label>Add a composition<select value="" onChange={e=>{if(e.target.value)void safe(async()=>{await api('/campaigns',json('POST',{...c,document_ids:[...c.document_ids,e.target.value]}));await refresh();});}}><option value="">Choose a project…</option>{docs.filter(d=>!c.document_ids.includes(d.id)).map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select></label><p className="small muted">The copy icon creates an editable mobile variant. Refine its layout in the editor before exporting.</p></article>)}</div>{!campaigns.length&&<div className="empty"><FolderOpen size={40}/><h2>Bring your creatives together</h2><p>Create a campaign, then add your editable compositions.</p></div>}</div>}
  {page==='Model Manager'&&<ModelManager onWorkbench={openComfyStudio} key={modelView} initialView={modelView} models={models} jobs={jobs} gpu={gpu} onRefresh={refresh} onError={setError}/>}
  </>}
  </div>}</main>
  {showNew&&<div className="modal-shade" onClick={()=>setShowNew(false)}><section role="dialog" aria-modal="true" aria-labelledby="new-title" className="modal panel padded" onClick={e=>e.stopPropagation()}><div className="row between"><h2 id="new-title">A new canvas</h2><button aria-label="Close dialog" onClick={()=>setShowNew(false)}><X size={19}/></button></div><p className="muted">Build something worth looking at.</p><form onSubmit={e=>{e.preventDefault();void safe(createDoc);}}><label>Project name<input autoFocus required maxLength={150} value={newName} onChange={e=>setNewName(e.target.value)}/></label><label>Canvas size<select value={newSize} onChange={e=>setNewSize(e.target.value)}>{[['1024x1024','Square · 1024 × 1024'],['1920x1080','Desktop hero · 1920 × 1080'],['1080x1920','Mobile story · 1080 × 1920'],['1080x1350','Social portrait · 1080 × 1350']].map(([v,t])=><option key={v} value={v}>{t}</option>)}</select></label><button className="primary full"><Plus size={16}/> Create project</button></form></section></div>}
  </div></StudioCatalogContext.Provider>;
}
const CopyIcon=()=> <SquarePen size={16}/>;
createRoot(document.getElementById('root')!).render(<App/>);
