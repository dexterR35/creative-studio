import { useEffect, useState } from 'react';
import { Cpu, Workflow } from 'lucide-react';
import { Model } from './api';
import { ImageDropzone } from './ImageDropzone';
import { PlannedModelCard, useInstallPlan } from './StudioPlans';
import { plannedModels, studioWorkspaces, WorkspaceId } from './studio-catalog';
import './StudioWorkspace.css';
import { ArtDirector } from './ArtDirector';
import { GenerationEmpty, GenerationLayout, GenerationResultsHeading, SourceImagePreview } from './GenerationLayout';
import type { StudioTool } from './ToolSwitcher';
import { ModelCompatibility, StudioField, StudioSetupActions } from './StudioComponents';

type Props={workspace:typeof studioWorkspaces[number];initialModelId?:string;models:Model[];onModels:()=>void;onToolChange:(tool:StudioTool)=>void;onError:(message:string)=>void;onUseVideo:(prompt:string)=>void;onUseImage:(prompt:string)=>void};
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

export function StudioWorkspace(props:Props){
 if(props.workspace.id==='cinema')return <CinemaWorkspace {...props}/>;
 return <WorkspaceDraft key={props.workspace.id} {...props}/>;
}

function CinemaWorkspace({models,onUseVideo,onUseImage,onModels,onError,onToolChange}:Props){
 const plan=useInstallPlan();
 return <ArtDirector onUseVideo={onUseVideo} onUseImage={onUseImage} onError={onError} onToolChange={onToolChange}>
  <div className="workspace-model-heading"><h2>Future cinematic workflows</h2><button type="button" onClick={onModels}><Cpu size={14}/> Future models</button></div>
  <div className="planned-model-grid">{plannedModels.filter(model=>model.workspace==='cinema').map(model=><PlannedModelCard key={model.id} model={model} models={models} saved={plan.ids.includes(model.id)} onToggle={()=>plan.toggle(model.id)}/>)}</div>
 </ArtDirector>;
}

function WorkspaceDraft({workspace,initialModelId,models,onModels,onError,onToolChange}:Props){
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
 const tool=workspace.id==='image-3d'?'image-3d':workspace.id==='video-tools'?'video':'generate';
 return <GenerationLayout tool={tool} toolHeading={workspace.id==='image-3d'?undefined:{title:workspace.page,icon:Icon}} onToolChange={onToolChange} controls={<>
    {workspace.id!=='audio'&&<div className="workspace-image-input"><label>{workspace.input}<span>Preview only</span></label><ImageDropzone label={workspace.input.toLowerCase()} preview={image} onRemove={()=>setImage(undefined)} onFiles={files=>setImage({url:URL.createObjectURL(files[0]),name:files[0].name})} onError={onError}/></div>}
    <StudioField label="Model" ariaLabel={workspace.page+' model'} value={draft.model} options={choices.map(model=>({value:model.id,label:model.name}))} onChange={model=>update({model})}/>
    <div className="workspace-field-row"><StudioField label="Quality" ariaLabel="Planned quality" value={draft.quality} options={['Draft','Balanced','Detailed']} onChange={quality=>update({quality})}/><StudioField label="Output" ariaLabel="Planned output format" value={draft.format} options={formats} onChange={format=>update({format})}/></div>
    <StudioField label={workspace.id==='audio'?'Script / sound direction':'Creative direction'} ariaLabel={workspace.page+' direction'} type="textarea" rows={4} value={draft.prompt} placeholder={directions[workspace.id]} onChange={prompt=>update({prompt})}/>
    <StudioSetupActions saved={saved} onSave={save} primary/><p className="workspace-save-note" role="status">{saved?'Saved in this browser. Image previews are temporary.':'Settings stay in this browser. Models are installed separately.'}</p>
 </>}>
  <GenerationResultsHeading title={workspace.output}><span className="pill">{draft.format}</span></GenerationResultsHeading>
  {image?<div className="comparison-card"><SourceImagePreview url={image.url} alt={image.name} caption="Source preview"/></div>
    :<GenerationEmpty icon={Icon} title="Plan your setup">{workspace.description}</GenerationEmpty>}
  <p className="small muted">This workspace requires a model and workflow adapter before it can generate.</p>
  <ModelCompatibility model={selected} models={models} saved={plan.ids.includes(selected.id)} onToggle={()=>plan.toggle(selected.id)} onModels={onModels}/>
  {choices.length>1&&<details className="workspace-other-models"><summary>Other model options · {choices.length-1}</summary><div className="planned-model-grid">{choices.filter(model=>model.id!==selected.id).map(model=><PlannedModelCard key={model.id} model={model} models={models} saved={plan.ids.includes(model.id)} onToggle={()=>plan.toggle(model.id)}/>)}</div></details>}
  {selected.workflow&&<div className="workspace-template-note"><Workflow size={16}/><div><strong>ComfyUI template reference</strong><code>{selected.workflow}</code><span>Available in your D: template collection. Import and runtime connection are still needed.</span></div></div>}
 </GenerationLayout>;
}

