import { useEffect, useState } from 'react';
import { ArrowRight, ArrowUpRight, Check, Cpu, LockKeyhole, Save, Workflow } from 'lucide-react';
import { Model } from './api';
import { ImageDropzone } from './ImageDropzone';
import { PlannedModelCard, useInstallPlan } from './StudioPlans';
import { plannedModels, studioWorkspaces, WorkspaceId } from './studio-catalog';
import './StudioWorkspace.css';
import { ArtDirector } from './ArtDirector';
import type { Page } from './main';
import { ModelCompatibility, StudioField, StudioOutputPanel, StudioPanel, StudioSetupActions } from './StudioComponents';
import { StudioPageHeading } from './StudioPageHeading';

type Props={workspace:typeof studioWorkspaces[number];initialModelId?:string;models:Model[];onModels:()=>void;onNavigate:(page:Page)=>void;onError:(message:string)=>void;onUseVideo:(prompt:string)=>void;onUseImage:(prompt:string)=>void};
type Draft={model:string;quality:string;format:string;prompt:string};
const outputFormats:Record<WorkspaceId,string[]>={
 'image-3d':['GLB','OBJ','PLY'],geometry:['Depth map · PNG','Normal map · PNG','Point cloud · PLY'],
 relight:['PNG','WebP'],cinema:['Keyframe · PNG','Video · MP4'],
 'video-tools':['MP4','Frame sequence · PNG'],audio:['WAV','MP3']
};
const directions:Record<WorkspaceId,string>={
 'image-3d':'Describe the object, materials and geometry you want to preserve…',
 geometry:'Describe the depth range, foreground and scene details…',
 relight:'Soft window light from the left, warm highlights, preserve the subject…',
 cinema:'Slow dolly in, 35 mm lens, soft side light, restrained movement…',
 'video-tools':'Describe restoration priorities or the motion you want to preserve…',
 audio:'Write your script or describe the sound, mood and duration…'
};

export function StudioWorkspace({workspace,initialModelId,models,onModels,onNavigate,onError,onUseVideo,onUseImage}:Props){
 if(workspace.id==='cinema')return <CinemaWorkspace models={models} onUseVideo={onUseVideo} onUseImage={onUseImage} onModels={onModels} onError={onError}/>;
 return <WorkspaceDraft key={workspace.id} workspace={workspace} initialModelId={initialModelId} models={models} onModels={onModels} onNavigate={onNavigate} onError={onError} onUseVideo={onUseVideo} onUseImage={onUseImage}/>;
}

function CinemaWorkspace({models,onUseVideo,onUseImage,onModels,onError}:Pick<Props,'models'|'onUseVideo'|'onUseImage'|'onModels'|'onError'>){
 const plan=useInstallPlan();const Icon=studioWorkspaces.find(item=>item.id==='cinema')!.icon;
 return <div className="future-workspace"><StudioPageHeading icon={Icon} title="Cinema Studio" description="Art direction, shot planning and future cinematic workflows." actions={<button type="button" onClick={onModels}><Cpu size={14}/> Future models</button>}/><ArtDirector onUseVideo={onUseVideo} onUseImage={onUseImage} onError={onError}/><div className="workspace-model-heading"><div><h2>Future cinematic workflows</h2><p>The art director works now. Automated keyframe-to-video workflows still need integration.</p></div></div><div className="planned-model-grid">{plannedModels.filter(model=>model.workspace==='cinema').map(model=><PlannedModelCard key={model.id} model={model} models={models} saved={plan.ids.includes(model.id)} onToggle={()=>plan.toggle(model.id)}/>)}</div></div>;
}

function WorkspaceDraft({workspace,initialModelId,models,onModels,onError}:Props){
 const choices=plannedModels.filter(model=>model.workspace===workspace.id);
 const formats=outputFormats[workspace.id];
 const [draft,setDraft]=useState<Draft>(()=>{
  const initial={model:choices.some(model=>model.id===initialModelId)?initialModelId!:choices[0].id,quality:'Balanced',format:formats[0],prompt:''};
  try{const saved=JSON.parse(localStorage.getItem('creative-studio.workspace.'+workspace.id)||'null');if(saved){if(initialModelId&&choices.some(model=>model.id===initialModelId))saved.model=initialModelId;if(saved.model==='depth-anything3')saved.model='da3-small';return {...initial,model:choices.some(item=>item.id===saved.model)?saved.model:initial.model,quality:['Draft','Balanced','Detailed'].includes(saved.quality)?saved.quality:initial.quality,format:formats.includes(saved.format)?saved.format:initial.format,prompt:typeof saved.prompt==='string'?saved.prompt:''};}}catch{}
  return initial;
 });
 const [image,setImage]=useState<{url:string;name:string}>();
 const [saved,setSaved]=useState(false);const plan=useInstallPlan();
 const selected=choices.find(model=>model.id===draft.model)||choices[0];
 const Icon=workspace.icon;
 useEffect(()=>()=>{if(image)URL.revokeObjectURL(image.url);},[image]);
 const update=(value:Partial<Draft>)=>{setSaved(false);setDraft(current=>({...current,...value}));};
 const save=()=>{try{localStorage.setItem('creative-studio.workspace.'+workspace.id,JSON.stringify(draft));setSaved(true);}catch{onError('This browser could not save the setup.');}};
 return <div className="future-workspace">
  <StudioPageHeading icon={Icon} title={workspace.page} description={workspace.description} actions={<span className="setup-chip"><span/> Setup planned</span>}/>
  <div className="workspace-stepper" aria-label="Planned workflow">{workspace.steps.map((step,index)=><div key={step}><span>{String(index+1).padStart(2,'0')}</span>{step}{index<workspace.steps.length-1&&<ArrowRight size={13}/>}</div>)}<small>Workspace preview</small></div>
  <div className="future-workbench">
   <StudioPanel className="workspace-setup" title="Setup" meta="Local draft">
    {workspace.id!=='audio'&&<div className="workspace-image-input"><label>{workspace.input}<span>Preview only</span></label><ImageDropzone label={workspace.input.toLowerCase()} preview={image} onRemove={()=>setImage(undefined)} onFiles={files=>setImage({url:URL.createObjectURL(files[0]),name:files[0].name})} onError={onError}/></div>}
    <StudioField label="Model" ariaLabel={workspace.page+' model'} value={draft.model} options={choices.map(model=>({value:model.id,label:model.name}))} onChange={model=>update({model})}/>
    <div className="workspace-field-row"><StudioField label="Quality" ariaLabel="Planned quality" value={draft.quality} options={['Draft','Balanced','Detailed']} onChange={quality=>update({quality})}/><StudioField label="Output" ariaLabel="Planned output format" value={draft.format} options={formats} onChange={format=>update({format})}/></div>
    <StudioField label={workspace.id==='audio'?'Script / sound direction':'Creative direction'} ariaLabel={workspace.page+' direction'} type="textarea" rows={4} value={draft.prompt} placeholder={directions[workspace.id]} onChange={prompt=>update({prompt})}/>
    <StudioSetupActions saved={saved} onSave={save} primary/><p className="workspace-save-note" role="status">{saved?'Saved in this browser. Image previews are temporary.':'Settings stay in this browser. Models are installed separately.'}</p>
   </StudioPanel>
   <StudioOutputPanel className="workspace-stage" icon={Icon} title={workspace.output} meta={draft.format} footer="Generation unavailable · Model and workflow setup required">
    <div className="workspace-stage-empty"><div className="workspace-wireframe" aria-hidden="true">{workspace.id==='image-3d'?<svg viewBox="0 0 200 200"><path d="M100 20 172 61 172 143 100 184 28 143 28 61Z M28 61 100 103 172 61 M100 103V184 M100 20V103 M28 143 100 103 172 143"/><path className="wireframe-inner" d="M64 40 136 82V164 M136 40 64 82V164 M28 102 100 144 172 102 M64 82 100 61 136 82 136 123 100 144 64 123Z"/></svg>:<Icon size={74} strokeWidth={.8}/>}</div><span className="workspace-preview-label">{workspace.id==='image-3d'?'YOUR NEXT DIMENSION':'YOUR NEXT CREATION'}</span><h2>{workspace.id==='image-3d'?'From a single image to a new perspective.':'A workspace for your next idea.'}</h2><p>Choose a workflow and save your setup.<br/>Results will appear here after the runtime is connected.</p><button type="button" onClick={onModels}><Cpu size={14}/> Explore future models <ArrowRight size={14}/></button></div>
   </StudioOutputPanel>
  </div>
  <ModelCompatibility model={selected} models={models} saved={plan.ids.includes(selected.id)} onToggle={()=>plan.toggle(selected.id)} onModels={onModels}/>
  {choices.length>1&&<details className="workspace-other-models"><summary>Other model options · {choices.length-1}</summary><div className="planned-model-grid">{choices.filter(model=>model.id!==selected.id).map(model=><PlannedModelCard key={model.id} model={model} models={models} saved={plan.ids.includes(model.id)} onToggle={()=>plan.toggle(model.id)}/>)}</div></details>}
  {selected.workflow&&<div className="workspace-template-note"><Workflow size={16}/><div><strong>ComfyUI template reference</strong><code>{selected.workflow}</code><span>Available in your D: template collection. Import and runtime connection are still needed.</span></div></div>}
 </div>;
}

