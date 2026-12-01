import { GenerationEmpty, GenerationLayout, GenerationResultsHeading } from './GenerationLayout';
import { useEffect, useRef, useState } from 'react';
import { Cpu, Download, Image, LoaderCircle, Sparkles, Undo2, WandSparkles } from 'lucide-react';
import { api, Asset, GenerationParams, Job, json, Model, Preset, PromptProvider, PromptStatus } from './api';
import { generationInputIssue, hiddenModels, imageModelDefaults, imageModelLabel, referenceImageSize } from './image-models';
import { GenerationMotion, isActive } from './GenerationMotion';
import { ResultActions, ResultGrid, ResultPreview } from './ResultGrid';
import type { StudioTool } from './ToolSwitcher';
import { ImageReferences } from './ImageReferences';
import { useImageCapabilities } from './useImageCapabilities';
import { ModelPicker } from './ModelPicker';
import { Palette, UserRound, SlidersHorizontal, ChevronDown } from 'lucide-react';
import { ImageGenerationSettings } from './ImageGenerationSettings';
import { ImageStarters } from './ImageStarters';
import { useSubmissionGuard } from './useSubmissionGuard';
import { MossControls, MossLayout, mossDefaults } from './MossImage';

const imageOrder=(id:string)=>{const i=['flux3-klein','flux3-klein-base','z-image-turbo','moss-image','qwen21-full','qwen21'].indexOf(id);return i<0?99:i;};

type Props=ResultActions&{jobs:Job[];models:Model[];presets:Preset[];params:GenerationParams;setParams:(p:GenerationParams)=>void;busy:boolean;connected:boolean;styles:{name:string;prompt:string}[];onGenerate:(override?:GenerationParams)=>Promise<unknown>;onModels:()=>void;onToolChange:(tool:StudioTool)=>void;focusId:string|null};
export function ImageStudio({jobs,models,presets,params,setParams,busy,connected,styles,onGenerate,onModels,onToolChange,focusId,...actions}:Props) {
 const submission=useSubmissionGuard();
 const inputIssue=generationInputIssue(params);
 const [expander,setExpander]=useState<PromptStatus|null>(null);const [expanding,setExpanding]=useState(false);const [original,setOriginal]=useState<string|null>(null);const [expandInfo,setExpandInfo]=useState('');
 const capabilities=useImageCapabilities(); const [referenceUploading,setReferenceUploading]=useState(false);
 const [directionFilter,setDirectionFilter]=useState<'style'|'character'|null>(null);
 const latestParams=useRef(params);latestParams.current=params;
 const expansionRequest=useRef(0);const expansionPending=useRef(false);
 const refreshExpander=useRef<()=>void>(()=>{});
 useEffect(()=>()=>{expansionRequest.current++;},[]);
 const [autoExpand,setAutoExpand]=useState(()=>{try{return localStorage.getItem('creative-studio.auto-expand')!=='0';}catch{return true;}});
 useEffect(()=>{
  let mounted=true;let checking=false;let timer:number|undefined;
  const check=()=>{
   if(!mounted||checking)return;
   checking=true;
   if(timer!==undefined){window.clearTimeout(timer);timer=undefined;}
   void api<PromptStatus>('/prompts/status').then(status=>{
    if(!mounted)return;
    const knownProvider=status.provider==='flux3';
    const legacy=status.official_only!==true;
    const next={...status,available:status.available&&knownProvider&&!legacy,provider:knownProvider?status.provider:null,...(legacy?{needs_restart:true,message:'Restart Studio to activate official-only prompt expansion.'}:{})};
    setExpander(next);
    if(!next.available||next.provider!=='flux3')timer=window.setTimeout(check,10000);
   }).catch(()=>{
    if(!mounted)return;
    setExpander({available:false,provider:null,model:null});
    timer=window.setTimeout(check,10000);
   }).finally(()=>{checking=false;});
  };
  refreshExpander.current=check;check();window.addEventListener('focus',check);
  return()=>{mounted=false;refreshExpander.current=()=>{};window.removeEventListener('focus',check);if(timer!==undefined)window.clearTimeout(timer);};
 },[]);
 useEffect(()=>{try{localStorage.setItem('creative-studio.auto-expand',autoExpand?'1':'0');}catch{}},[autoExpand]);
 const isMoss=params.model==='moss-image';
 const showGuidance=['qwen21-full','flux3-klein-base'].includes(params.model) || (isMoss && params.moss?.turbo===false);
 const hasReferences=!!params.reference_ids?.length; const supportsReferences=isMoss||['qwen21','qwen21-full','flux3-klein','flux3-klein-base'].includes(params.model);
 const isFlux3=params.model.startsWith('flux3');const words=params.prompt.trim().split(/\s+/).filter(Boolean).length;
 const expansionReady=!!expander?.available&&!!expander.provider;
 const autoExpansionBlocked=autoExpand&&isFlux3&&!hasReferences&&words<60&&!expansionReady;
 const providerLabel=expander?.needs_restart?(expander.message||'Restart Studio to activate official-only prompt expansion.'):expansionReady?(expander?.label||'Official FLUX 3 prompt upsampler'):expander?'Prompt expansion unavailable':'Checking prompt expansion…';
 // Expand locally with the displayed provider; keep the short request available through Undo.
 const expand=async()=>{
  if(expansionPending.current)return null;
  if(!expander?.available||!expander.provider){actions.onError(expander?.needs_restart?(expander.message||'Restart Studio to activate the new prompt upsampler.'):'Prompt expansion is unavailable. Set up the official upsampler or turn off Auto-expand to use your original prompt.');return null;}
  const provider=expander.provider;
  const request=++expansionRequest.current;const source=latestParams.current;
  expansionPending.current=true;setExpanding(true);
  try{
   const r=await api<{prompt:string;model:string;provider:PromptProvider;seconds:number}>('/prompts/expand',json('POST',{prompt:source.prompt,width:source.width,height:source.height,expected_provider:provider}));
   if(request!==expansionRequest.current)return null;
   if(r.provider!==provider)throw new Error('The prompt expansion provider changed. Check the selected provider and try again.');
   const latest=latestParams.current;
   if(JSON.stringify(latest.reference_ids||[])!==JSON.stringify(source.reference_ids||[])||latest.prompt!==source.prompt||latest.width!==source.width||latest.height!==source.height||latest.model!==source.model){
    actions.onError('Your prompt, model or canvas changed while expansion was running. Expand again to use your latest settings.');return null;
   }
   setOriginal(source.prompt);setExpandInfo(`Expanded by official FLUX 3 in ${r.seconds}s`);
   const next={...latest,prompt:r.prompt};setParams(next);return next;
  }catch(e){if(request===expansionRequest.current){actions.onError((e as Error).message);refreshExpander.current();}return null;}
  finally{if(request===expansionRequest.current){expansionPending.current=false;setExpanding(false);}}
 };
 const submit=async()=>{if(inputIssue||busy||referenceUploading||hasReferences&&!capabilities.references||expansionPending.current||!connected||!params.prompt.trim()||!models.find(m=>m.id===params.model)?.runnable)return;await submission.run(async()=>{if(autoExpand&&isFlux3&&!hasReferences&&words<60){const next=await expand();if(!next)return;await onGenerate(next);}else await onGenerate();});};
 const [preview,setPreview]=useState<Job|null>(null);const [filter,setFilter]=useState('all');const [search,setSearch]=useState('');
 const history=jobs.filter(j=>j.type==='generation').sort((a,b)=>b.created_at.localeCompare(a.created_at));
 const active=history.find(j=>j.id===focusId&&isActive(j))||history.find(isActive);
 const visible=history.filter(j=>j.id!==active?.id&&j.payload.prompt.toLowerCase().includes(search.toLowerCase())&&(filter==='all'||(filter==='completed'?j.status==='completed':['failed','cancelled'].includes(j.status))));
 const providerStatus=expander?.needs_restart?<div className="notice" role="status">{providerLabel} Your settings will stay here while this page reconnects.</div>:<div className="prompt-provider" role="status"><strong>{providerLabel}</strong>{expander?.message&&<small>{expander.message}</small>}{autoExpansionBlocked&&<small>Turn off Auto-expand to generate with your original prompt.</small>}{expander&&expander.provider!=='flux3'&&<button type="button" onClick={onModels}><Download size={12}/>{expander.official?.installed?'Check official setup':'Set up official FLUX 3'}</button>}</div>;
 return <><GenerationLayout tool="generate" onToolChange={onToolChange} controls={
  <form className="generation-form" onSubmit={e=>{e.preventDefault();void submit();}}>
    <ModelPicker label="Model" models={models.filter(m=>(!m.task||m.task==='image')&&!hiddenModels.has(m.id)).sort((a,b)=>imageOrder(a.id)-imageOrder(b.id))} value={params.model} onChange={id=>setParams({...params,model:id,...imageModelDefaults(id),
      ...(id!=='moss-image'&&Math.max(params.width,params.height)>1536?{width:1024,height:1024}:{}),
      moss:id==='moss-image'?mossDefaults:undefined,
      reference_ids:id==='moss-image'?(params.reference_ids||[]).slice(0,1):['qwen21','qwen21-full','flux3-klein','flux3-klein-base'].includes(id)?params.reference_ids:[]})}/>
    {!models.find(m=>m.id===params.model)?.runnable&&<button type="button" className="primary full" onClick={onModels}><Download size={14}/> Set up {imageModelLabel(params.model)}</button>}
    {supportsReferences?<><ImageReferences label={isMoss?'Source image':'Reference images'} value={params.reference_ids||[]} onChange={(ids,firstImage)=>setParams({...latestParams.current,reference_ids:ids,...(firstImage?referenceImageSize(firstImage):{})})} assets={actions.assets} max={isMoss?1:4} disabled={expanding} onError={actions.onError} onBusyChange={setReferenceUploading}/>{hasReferences&&<p className="reference-help">{isMoss?'Describe the edited result. Image edit strength controls how far it can change.':'Image 1 is your main image. Describe what to keep and what to change; use the other images as references.'}</p>}{hasReferences&&capabilities.checked&&!capabilities.references&&<div className="notice" role="status">Restart Studio to enable image references. Your images and prompt will stay here.</div>}</>:<p className="reference-help">Choose Qwen Image, FLUX 3, or MOSS-Image to use a source image.</p>}
    {isMoss&&<MossControls params={params} onChange={setParams}/>}
    <div className="direction-heading">CREATIVE DIRECTIONS</div>
    <div className="direction-tiles"><button type="button" className={directionFilter==='style'?'selected':''} onClick={()=>setDirectionFilter(directionFilter==='style'?null:'style')}><Palette size={19}/><span>Style</span></button><button type="button" className={directionFilter==='character'?'selected':''} onClick={()=>setDirectionFilter(directionFilter==='character'?null:'character')}><UserRound size={19}/><span>Character</span></button><button type="button" onClick={()=>onToolChange('styles')}><WandSparkles size={19}/><span>My presets</span></button></div>
    {directionFilter&&<div className="direction-options"><div className="style-chips">{directionFilter==='style'&&styles.map(style=><button type="button" key={style.name} onClick={()=>setParams({...params,prompt:params.prompt+', '+style.prompt})}>{style.name}</button>)}{presets.filter(p=>p.kind===directionFilter).map(p=><button type="button" key={p.id} onClick={()=>setParams({...params,prompt:params.prompt+', '+p.prompt})}>{p.name}</button>)}</div>{directionFilter==='character'&&!presets.some(p=>p.kind==='character')&&<p>No character presets yet. Save one in Style & Character.</p>}</div>}
    <details className="image-starter-presets"><summary><Sparkles size={13}/><span>Product shots & image looks</span><ChevronDown size={13}/></summary><ImageStarters compact onUseImage={prompt=>{setParams({...params,prompt});setOriginal(null);setExpandInfo('');}}/></details>
    <div className="prompt-field"><div className="label-row prompt-label"><span>PROMPT</span>{original!==null&&<button type="button" className="prompt-undo" onClick={()=>{setParams({...params,prompt:original});setOriginal(null);setExpandInfo('');}}><Undo2 size={12}/> Undo</button>}</div>
      <div className="prompt-composer"><textarea className="prompt-input" aria-label="Describe your image" placeholder="Describe your image, its lighting, composition and atmosphere…" required maxLength={4000} value={params.prompt} onChange={e=>{setParams({...params,prompt:e.target.value});setOriginal(null);setExpandInfo('');}}/>
        <div className="prompt-composer-footer">{isFlux3&&!hasReferences?<label className="auto-expand"><input type="checkbox" checked={autoExpand} disabled={expanding} onChange={e=>setAutoExpand(e.target.checked)}/><span>AI prompt</span></label>:<span className="muted">{hasReferences?'Reference edit':`${words} words`}</span>}{!isMoss&&<button type="button" className="expand-button" disabled={hasReferences||referenceUploading||expanding||!expansionReady||!params.prompt.trim()} title={providerLabel} onClick={()=>void expand()}>{expanding?<LoaderCircle size={13} className="spin"/>:<WandSparkles size={13}/>}{expanding?'Writing…':'Expand'}</button>}</div>
      </div>
      {!isMoss&&(hasReferences?<p className="reference-help">Describe the complete result and your requested changes. Your edit instructions are used directly.</p>:providerStatus)}{original!==null&&<div className="expand-info"><span>{expandInfo} · {words} words</span></div>}
    </div>
    <label className="compact-select-label">FORMAT<select aria-label="Image format" value={`${params.width}x${params.height}`} onChange={e=>{const [width,height]=e.target.value.split('x').map(Number);setParams({...params,width,height});}}>{!['1024x1024','1344x768','768x1344','1216x832','1216x1216','1472x832','832x1472','1536x1024','1024x1536','512x512',...(isMoss?['1600x912']:[])].includes(`${params.width}x${params.height}`)&&<option value={`${params.width}x${params.height}`}>Reference · {params.width} × {params.height}</option>}{[['1024x1024','1:1 · 1024 × 1024'],['1344x768','16:9 · 1344 × 768'],['768x1344','9:16 · 768 × 1344'],['1216x832','3:2 · 1216 × 832'],['1216x1216','1:1 · 1216 × 1216'],['1472x832','16:9 · 1472 × 832'],['832x1472','9:16 · 832 × 1472'],['1536x1024','3:2 · 1536 × 1024'],['1024x1536','2:3 · 1024 × 1536'],['512x512','Test · 512 × 512'],...(isMoss?[['1600x912','MOSS sheet · 1600 × 912']]:[])].map(([v,t])=><option key={v} value={v}>{t}</option>)}</select></label>
    <details className="advanced-settings"><summary><SlidersHorizontal size={14}/><span>{params.steps} steps · {showGuidance?`Guidance ${params.guidance}`:'No guidance'}</span><ChevronDown size={13}/></summary><ImageGenerationSettings params={params} onChange={setParams}/>{showGuidance&&<label>Negative prompt<textarea rows={2} maxLength={4000} value={params.negative_prompt} onChange={e=>setParams({...params,negative_prompt:e.target.value})}/></label>}<p className="small muted">{params.model==='flux3-klein-base'?'Base · 50 steps and guidance 3.5 recommended.':params.model==='qwen21'?'Turbo uses a fixed eight-step schedule.':`${imageModelDefaults(params.model, params.moss?.turbo).steps} steps recommended.`}</p></details>
    <div className="generate-submit">{inputIssue&&params.prompt.trim()&&<p className="error-text" role="alert">{inputIssue}</p>}<button className="primary full generate-button" aria-busy={submission.busy||busy||expanding} disabled={!!inputIssue||submission.disabled||busy||referenceUploading||hasReferences&&!capabilities.references||expanding||autoExpansionBlocked||!connected||!params.prompt.trim()||!models.find(m=>m.id===params.model)?.runnable}>{submission.busy||busy||expanding?<LoaderCircle size={17} className="spin"/>:<Sparkles size={17}/>} {expanding?'Writing detailed prompt…':submission.busy||busy?'Queuing…':submission.coolingDown?'Please wait…':'Generate image'}</button></div>
  </form>}><GenerationResultsHeading title="Creations" count={history.length}><div className="results-controls"><input aria-label="Search image results" placeholder="Search creations…" value={search} onChange={e=>setSearch(e.target.value)}/><label className="results-filter"><select aria-label="Filter image results" value={filter} onChange={e=>setFilter(e.target.value)}><option value="all">All results</option><option value="completed">Completed</option><option value="attention">Needs attention</option></select></label></div></GenerationResultsHeading>
  {isMoss&&<MossLayout params={params} onChange={setParams}/>}
  {active&&<div className="live-generation"><GenerationMotion job={active} onCancel={()=>actions.onCancel?.(active)}/></div>}
  {visible.length?<ResultGrid jobs={visible} {...actions} onSelect={setPreview}/>:!active&&<GenerationEmpty icon={Image} title={history.length?'No matching creations':'Make something yours.'}>{history.length?'Try another search or filter.':'Describe an idea and create your first image.'}</GenerationEmpty>}
  </GenerationLayout>{preview&&<ResultPreview job={preview} onClose={()=>setPreview(null)}/>}</>;
}
