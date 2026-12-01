import { useState } from 'react';
import { ArrowRight, Bookmark, Check, Film, Image, Music2 } from 'lucide-react';
import { api, Asset, download, GenerationParams, Model } from './api';
import { ImageReferences } from './ImageReferences';
import { MediaDropzone } from './MediaDropzone';
import { useInstallPlan } from './StudioPlans';
import { plannedModels } from './studio-catalog';
import { StudioFeature } from './studio-features';
import { BackgroundStudio } from './BackgroundStudio';
import { GenerationLayout, GenerationResultsHeading } from './GenerationLayout';
import type { StudioTool } from './ToolSwitcher';
import './FeatureWorkspace.css';
import { ModelCompatibility, StudioField, StudioSetupActions } from './StudioComponents';
import { DepthVariants } from './DepthVariants';
import { SourceRequirements } from './SourceRequirements';

export type FeatureVideoSettings={model:string;assetId?:string;duration?:number;size?:string;audio?:boolean};
type Props={feature:StudioFeature;initialModelId?:string;models:Model[];assets:Asset[];onError:(message:string)=>void;onModels:()=>void;onUseImage:(prompt:string,refs:string[],model:string,settings?:Partial<Pick<GenerationParams,'steps'|'seed'|'width'|'height'>>)=>void;onUseVideo:(prompt:string,settings:FeatureVideoSettings)=>void;onEditor:(asset:Asset)=>Promise<unknown>;onToolChange:(tool:StudioTool)=>void;onUpscale:(asset:Asset)=>void};

function readFeatureSetup(id:string){
 try {
  const saved=JSON.parse(localStorage.getItem('creative-studio.feature.'+id)||'null');
  if(saved)return saved;
  if(id==='depth-map'){
   const depth=JSON.parse(localStorage.getItem('creative-studio.feature.depth-anything3')||'null');
   if(depth)return {...depth,variantId:depth.variantId||'da3-small'};
  }
  if(id==='depth-map'||id==='relight'){
   const savedWorkspace=JSON.parse(localStorage.getItem('creative-studio.workspace.'+(id==='depth-map'?'geometry':'relight'))||'null');
   if(savedWorkspace)return {
    prompt:savedWorkspace.prompt,
    variantId:savedWorkspace.model==='depth-anything3'?'da3-small':savedWorkspace.model,
    values:{detail:savedWorkspace.quality==='Detailed'?'High':savedWorkspace.quality,map:savedWorkspace.format==='Normal map · PNG'?'Surface normals':savedWorkspace.format==='Point cloud · PLY'?'Point cloud':undefined},
   };
  }
 }catch{}
 return null;
}

export function FeatureWorkspace(props:Props){
 if(props.feature.mode==='editor')return <BackgroundStudio assets={props.assets} onEditor={props.onEditor} onError={props.onError} onToolChange={props.onToolChange}/>;
 return <FeatureSetup {...props}/>;
}

function FeatureSetup({feature,initialModelId,models,assets,onError,onModels,onUseImage,onUseVideo,onUpscale,onToolChange}:Props){
 const variants=feature.modelFamily?plannedModels.filter(item=>item.id===feature.model||item.family===feature.modelFamily):[];
 const [savedSetup]=useState(()=>readFeatureSetup(feature.id));
 const [variantId,setVariantId]=useState(()=>variants.find(item=>item.id===initialModelId)?.id||variants.find(item=>item.id===savedSetup?.variantId)?.id||feature.model);
 const model=plannedModels.find(item=>item.id===variantId)||plannedModels.find(item=>item.id===feature.model)!;const plan=useInstallPlan();
 const [draft,setDraft]=useState(()=>{const base={prompt:'',values:Object.fromEntries(feature.fields.map(field=>[field.id,field.value]))};if(typeof savedSetup?.prompt==='string'){base.prompt=savedSetup.prompt.slice(0,2500);if(model.capabilities?.includes(savedSetup.values?.modelOutput))base.values.modelOutput=savedSetup.values.modelOutput;for(const field of feature.fields){const value=savedSetup.values?.[field.id];if(typeof value!=='string')continue;if(field.options&&!value.split('|').filter(Boolean).every(part=>field.options!.some(option=>(typeof option==='string'?option:option.value)===part)))continue;if(field.type==='number'&&(!Number.isFinite(Number(value))||Number(value)<(field.min??-Infinity)||Number(value)>(field.max??Infinity)))continue;if(field.type==='color'&&!/^#[\da-f]{6}$/i.test(value))continue;base.values[field.id]=value;}}return base;});
 const [refs,setRefs]=useState<string[]>([]);const [saved,setSaved]=useState(false);const [uploading,setUploading]=useState(false);
 const imageModels=models.filter(item=>(!item.task||item.task==='image')&&['flux3-klein','flux3-klein-base','qwen21','qwen21-full'].includes(item.id));
 const [imageModel]=useState(()=>{try{const stored=JSON.parse(localStorage.getItem('creative-studio.feature.'+feature.id)||'null')?.imageModel;if(imageModels.some(item=>item.id===stored))return stored as string;}catch{}return imageModels.find(item=>item.id==='flux3-klein'&&item.runnable)?.id||imageModels.find(item=>item.runnable)?.id||'flux3-klein';});
 const presetOnly=feature.mode==='image';const genSettings=['steps','seed','width','height'];
 const fields=feature.fields.filter(field=>{
  if(presetOnly)return !genSettings.includes(field.id);
  if(feature.id==='depth-map')return field.id!==(variantId==='moge2'?'resolution':'map');
  return true;
 });
 const variantOutputs=model.capabilities||[];
 const variantOutput=variantOutputs.includes(draft.values.modelOutput)?draft.values.modelOutput:variantOutputs[0];
 const selectVariant=(id:string)=>{const next=variants.find(item=>item.id===id);if(!next)return;setVariantId(id);setSaved(false);setDraft(current=>({...current,values:{...current.values,modelOutput:next.capabilities?.[0]||''}}));if(!next.capabilities?.includes('Pose estimation'))setRefs(current=>current.slice(0,1));};
 const maxImages=feature.modelFamily&&!model.capabilities?.includes('Pose estimation')?1:feature.images;
 const displayValue=(field:typeof feature.fields[number])=>draft.values[field.id].split('|').filter(Boolean).map(value=>{const option=field.options?.find(option=>(typeof option==='string'?option:option.value)===value);return typeof option==='object'?option.label:value;}).join(', ');
 const variables=Object.fromEntries(feature.fields.map(field=>[field.id,displayValue(field)]));variables.details=draft.prompt.trim();
 const used=new Set<string>();
 const templatePrompt=feature.promptTemplates?.map(template=>template.replace(/<ref_image_(\d+)>/g,(_,index)=>'reference image '+(Number(index)+1)).replace(/\{([\w-]+)\}/g,(_,key)=>{used.add(key);return variables[key]||'';})).join('\n');
 const controls=fields.filter(field=>!used.has(field.id)&&!(templatePrompt&&['steps','seed','width','height'].includes(field.id))).map(field=>`${field.label}: ${displayValue(field)}`).filter(line=>line.split(': ').slice(1).join(': ').trim());
 const prompt=[templatePrompt||feature.prompt,used.has('details')?'':draft.prompt.trim(),...(variantOutput?['Output: '+variantOutput]:[]),...controls].filter(Boolean).join('\n');
 function existingPromptLimit(){return feature.mode==='image'||feature.mode==='video';}
 const validFields=(!existingPromptLimit()||prompt.length<=4000)&&fields.every(field=>(!field.required||!!draft.values[field.id].trim())&&(field.type!=='number'||draft.values[field.id]!==''&&Number.isFinite(Number(draft.values[field.id]))&&Number(draft.values[field.id])>=(field.min??-Infinity)&&Number(draft.values[field.id])<=(field.max??Infinity)));
 const hasRefs=refs.length>=(feature.minImages||0);const existing=feature.mode!=='planned';const Icon=feature.group==='Image'?Image:feature.group==='Audio'?Music2:Film;
 const save=()=>{try{localStorage.setItem('creative-studio.feature.'+feature.id,JSON.stringify({...draft,imageModel,variantId}));setSaved(true);}catch{onError('This browser could not save the setup.');}};
 const handoff=async()=>{if(uploading||!validFields||!hasRefs)return;if(feature.mode==='image'){const settings:Partial<Pick<GenerationParams,'steps'|'seed'|'width'|'height'>>={};for(const key of ['steps','seed','width','height'] as const){const value=Number(draft.values[key]);if(draft.values[key]!==undefined&&Number.isSafeInteger(value)&&(key==='seed'?value>=-1&&value<=4294967295:key==='steps'?value>=1&&value<=80:value>=256&&value<=1536&&value%64===0))settings[key]=value;}onUseImage(prompt,refs,imageModel,presetOnly?undefined:settings);}else if(feature.mode==='video')onUseVideo(prompt,{model:feature.id==='video'?'ltx25':'h3',assetId:refs[0],duration:Number(draft.values.duration)||6,size:draft.values.format,audio:draft.values.sound!=='Off'});else {const asset=assets.find(item=>item.id===refs[0])||(await api<Asset[]>('/assets')).find(item=>item.id===refs[0]);if(!asset){onError('Choose an image from your library first.');return;}if(feature.mode==='upscale')onUpscale(asset);}};
 const action=feature.mode==='image'?'Open in Image Generator':feature.mode==='video'?'Open in Video Generator':'Open in Image Upscaler';
 return <GenerationLayout tool={feature.group==='Video'?'video':'generate'} toolHeading={{title:feature.name,icon:Icon}} onToolChange={onToolChange} controls={<>
 {maxImages&&<div className="feature-reference"><ImageReferences label={maxImages===1?'Reference image':'Reference images'} value={refs} onChange={setRefs} assets={assets} max={maxImages} onError={onError} onBusyChange={setUploading}/>{!!feature.minImages&&<small>{feature.minImages} reference{feature.minImages>1?'s':''} required for this setup</small>}{feature.imageLabels&&<small>{feature.imageLabels.map((label,index)=>`${index+1}: ${label}`).join(' · ')}</small>}</div>}
 {feature.video&&<label className="feature-media-label">Source / guide video<MediaDropzone kind="video" label="guide video" onError={onError}/></label>}{feature.audio&&<label className="feature-media-label">Speaker / audio reference<MediaDropzone kind="audio" label="audio reference" onError={onError}/></label>}
 {variants.length>0&&<StudioField label="Depth model" value={variantId} options={variants.map(item=>({value:item.id,label:item.parameters?`${item.name} · ${item.parameters}`:item.name}))} onChange={selectVariant}/>}
 {model.parameters&&<div className="model-variant-meta"><span>{model.parameters} parameters</span><span className={model.license?.includes('NC')?'license-tag noncommercial':'license-tag'}>{model.license}</span></div>}
 {model.license?.includes('NC')&&<small className="noncommercial-note">Non-commercial model license</small>}
 {variantOutputs.length>0&&<StudioField label="Depth output" value={variantOutput||''} options={variantOutputs} onChange={value=>{setSaved(false);setDraft(current=>({...current,values:{...current.values,modelOutput:value}}));}}/>}
 <div className="feature-fields">{fields.map(field=><StudioField key={field.id} label={field.label} value={draft.values[field.id]} type={field.type} options={field.options} min={field.min} max={field.max} step={field.step} maxChoices={field.maxChoices} required={field.required} maxLength={field.type==='textarea'?2500:500} onChange={value=>{setSaved(false);setDraft(current=>({...current,values:{...current.values,[field.id]:value}}));}}/>)}</div>
 <StudioField label={feature.group==='Audio'?'Script / sound direction':'Extra direction'} ariaLabel="Feature creative direction" type="textarea" rows={4} maxLength={2500} placeholder="Describe your subject, action, mood or requested changes…" value={draft.prompt} onChange={value=>{setSaved(false);setDraft(current=>({...current,prompt:value}));}}/>
 {!validFields&&<p className="feature-field-error" role="alert">Complete required fields, check numeric ranges and keep the composed prompt within 4,000 characters.</p>}<StudioSetupActions saved={saved} disabled={!validFields} onSave={save} onExport={()=>download(new Blob([JSON.stringify({format:'creative-studio.feature-plan',version:1,feature:feature.id,model:model.id,prompt,settings:{...Object.fromEntries(fields.map(field=>[field.id,draft.values[field.id]])),...(variantOutput?{modelOutput:variantOutput}:{})},reference_ids:refs,media:'Local media previews are not included',execution:existing?'handoff':'adapter-required'},null,2)],{type:'application/json'}),feature.id+'-setup.json')}/><small className="feature-local-note" role="status">{saved?'Saved in this browser.':'Settings can be saved locally.'} Media previews are temporary.</small>
 {existing&&<div className="generate-submit"><button type="button" className="primary full" disabled={!hasRefs||uploading||!validFields||(feature.mode==='video'&&!draft.prompt.trim())} onClick={()=>void handoff().catch(error=>onError((error as Error).message))}>{action} <ArrowRight size={14}/></button></div>}
 </>}>
 <GenerationResultsHeading title="Setup preview"><span className="pill">{presetOnly?'Prompt preset':existing?'Tool handoff':'Adapter planned'}</span></GenerationResultsHeading>
 <p className="small muted">{feature.description}</p>
 <div className="feature-prompt-preview"><strong>Composed direction</strong><p>{prompt||'Choose settings to build your direction.'}</p></div>
 {feature.note&&!presetOnly&&<p className="small muted">{feature.note}</p>}
 {!existing&&<p className="small muted">This operation needs a workflow adapter before it can generate.</p>}
 {!existing&&<button type="button" onClick={()=>plan.toggle(model.id)}>{plan.ids.includes(model.id)?<Check size={14}/>:<Bookmark size={14}/>} {plan.ids.includes(model.id)?'In install plan':'Save model setup'}</button>}
 {variants.length>0&&<DepthVariants selected={variantId} onSelect={selectVariant}/>}{!presetOnly&&<ModelCompatibility model={model} models={models} saved={plan.ids.includes(model.id)} onToggle={()=>plan.toggle(model.id)} onModels={onModels} existing={existing} source={feature.modelFamily?undefined:'https://github.com/neuregex/freefield/tree/main/apps/'+(feature.sourceApp||feature.id)}/>}{!presetOnly&&variantId===feature.model&&feature.sourceModelIds&&<SourceRequirements ids={feature.sourceModelIds}/>}</GenerationLayout>;
}
