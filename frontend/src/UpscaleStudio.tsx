import { useRef, useState } from 'react';
import { ArrowDownToLine, ArrowRight, Layers, Maximize2 } from 'lucide-react';
import { api, Asset, download, Job, json, Model, upload } from './api';
import { GenerationMotion, isActive } from './GenerationMotion';
import { ResultActions, ResultGrid } from './ResultGrid';
import { StudioTool, ToolSwitcher } from './ToolSwitcher';
import { ModelPicker } from './ModelPicker';
import { ImageDropzone } from './ImageDropzone';
import { useSubmissionGuard } from './useSubmissionGuard';

// Matches scripts/native_seedvr.py: 1536 px tiles with 256 px overlap.
const seedTiles=(length:number)=>length<=1536?1:Math.ceil((length-1536)/1280)+1;

function Comparison({before,after}: {before:string;after:string}) {
  const [position,setPosition]=useState(50);const [zoom,setZoom]=useState(1);
  return <><div className="image-comparison" data-testid="image-comparison"><div className="comparison-plane"><img src={after} alt="Enhanced image" style={{transform:`scale(${zoom})`}}/></div><div className="comparison-plane comparison-before" style={{clipPath:`inset(0 ${100-position}% 0 0)`}}><img src={before} alt="Original image" style={{transform:`scale(${zoom})`}}/></div><span className="compare-label before">Before</span><span className="compare-label after">After</span><div className="comparison-divider" style={{left:position+'%'}}><span>‹ ›</span></div><input type="range" min="0" max="100" value={position} aria-label="Before and after comparison" onChange={e=>setPosition(+e.target.value)}/></div><div className="comparison-zoom"><span>Zoom to inspect</span><input type="range" aria-label="Comparison zoom" min="1" max="3" step=".1" value={zoom} onChange={e=>setZoom(+e.target.value)}/><span>{Math.round(zoom*100)}%</span></div></>;
}

type Props=ResultActions&{jobs:Job[];models:Model[];source:Asset|null;onSource:(a:Asset|null)=>void;onRefresh:()=>Promise<void>;onModels:()=>void;onToolChange:(tool:StudioTool)=>void};
export function UpscaleStudio({jobs,models,source,onSource,onRefresh,onModels,onToolChange,...actions}:Props) {
  const [factor,setFactor]=useState<2|4>(2);const [selected,setSelected]=useState<string|null>(null);const submission=useSubmissionGuard();const busy=submission.disabled;const [importing,setImporting]=useState(false);
  const [modelId,setModelId]=useState('realesrgan-x4');const [seed,setSeed]=useState(42);const [color,setColor]=useState('lab');
  const workspace=useRef<HTMLElement>(null);
  const history=jobs.filter(j=>j.type==='upscale').sort((a,b)=>b.created_at.localeCompare(a.created_at));
  const sourceId=(j:Job)=>(j.payload as unknown as {asset_id:string}).asset_id;
  const jobFactor=(j:Job)=>(j.payload as unknown as {factor?:2|4}).factor||2;
  const matchesSettings=(j:Job)=>sourceId(j)===source?.id&&j.payload.model===modelId&&jobFactor(j)===factor;
  const current=history.find(j=>j.id===selected&&matchesSettings(j))||history.find(matchesSettings);
  const output=actions.assets.find(a=>a.id===current?.result?.asset_id);
  const model=models.find(m=>m.id===modelId);const limit=model?.max_output_pixels||40_000_000;const isSeed=modelId.startsWith('seedvr2');const tooLarge=!!source&&source.width*source.height*factor**2>limit;
  const importFile=async(file?:File)=>{if(!file)return;setImporting(true);try{const asset=await upload(file,file.name);onSource(asset);setSelected(null);await onRefresh();}catch(e){actions.onError((e as Error).message);}finally{setImporting(false);}};
  const submit=async()=>{if(!source||importing||tooLarge||isActive(current)||!model?.runnable)return;await submission.run(async()=>{try{const job=await api<Job>('/upscales',json('POST',{asset_id:source.id,factor,model:modelId,seed,color_correction:color}));setSelected(job.id);await onRefresh();}catch(e){actions.onError((e as Error).message);}});};
  const save=async()=>{if(!output)return;try{const r=await fetch(output.url);if(!r.ok)throw new Error('Download failed.');download(await r.blob(),`enhanced-${factor}x-${output.id.slice(0,8)}.png`);}catch(e){actions.onError((e as Error).message);}};
  return <div className="generator-layout creative-layout upscale-layout"><section className="generation-controls panel"><ToolSwitcher tool="upscale" onChange={onToolChange}/><div className="upscale-controls"><ImageDropzone label="source image" busy={importing} onFiles={files=>importFile(files[0])} onError={actions.onError} preview={source?{url:source.url,name:'Source for enhancement'}:undefined} onRemove={()=>onSource(null)}/>
    {source&&<div className="source-details"><strong>{source.name}</strong><span>{source.width} × {source.height} · Original</span></div>}
    <ModelPicker label="Enhancement model" models={models.filter(m=>m.task==='upscale')} value={modelId} onChange={id=>{const next=models.find(m=>m.id===id);setModelId(id);setSelected(null);if(source&&source.width*source.height*factor**2>(next?.max_output_pixels||40_000_000))setFactor(2);}}/>
    <label>Scale<select aria-label="Upscale scale" value={factor} onChange={e=>{setFactor(+e.target.value as 2|4);setSelected(null);}}>{([2,4] as const).map(scale=><option key={scale} value={scale}>{scale}×{source?` · ${source.width*scale} × ${source.height*scale}`:''}</option>)}</select></label>
    <div className="upscale-model"><Maximize2 size={17}/><div><strong>{model?.name||'Checking model…'}</strong><span>{model?.description||'Fast local enhancement · preserves composition'}</span></div></div>
    {source&&<div className="upscale-size"><span>{source.width} × {source.height}</span><ArrowRight size={13}/><strong>{source.width*factor} × {source.height*factor}</strong></div>}
    {tooLarge&&<p className="error-text">{factor===4&&source.width*source.height*4<=limit?`4× would be ${((source.width*4)*(source.height*4)/1e6).toFixed(1)} megapixels. This model goes up to ${(limit/1e6).toFixed(0)} megapixels here, so choose 2×.`:`This image is too large for ${model?.name||"this model"} even at 2×. Choose a smaller image.`}</p>}
    {isSeed&&<div className="seed-settings"><label>Color preservation<select value={color} onChange={e=>setColor(e.target.value)}><option value="lab">Keep source colors · LAB</option><option value="wavelet">Preserve broad tones · Wavelet</option><option value="adain">Match overall tint · AdaIN</option><option value="none">Use model colors</option></select></label><label>Restoration seed<input type="number" min="0" max="4294967295" required step="1" value={Number.isFinite(seed)?seed:''} onChange={e=>setSeed(e.target.valueAsNumber)}/></label><p className="upscale-help">SeedVR restores natural detail with diffusion. It can change fine textures and takes longer than sharpening models.{source&&source.width*source.height*factor**2>4_194_304?` Large outputs are restored in ${seedTiles(source.width*factor)*seedTiles(source.height*factor)} overlapping tiles, so this can take several minutes.`:""}</p></div>}
    {!model?.runnable?<button className="primary full" onClick={onModels}>Set up upscaler</button>:<button className="primary full" disabled={!source||busy||isActive(current)||tooLarge||importing} onClick={()=>void submit()}><Maximize2 size={16}/>{busy?'Queuing…':`Upscale image · ${factor}×`}</button>}
    <p className="upscale-help">Your original stays untouched. Drag the comparison line to inspect the enhanced result.</p>
  </div></section><section className="creations-workspace" ref={workspace}><header className="creations-heading"><div><span className="eyebrow">A NEW LEVEL OF DETAIL</span><h1>Image Upscaler</h1><p>Enlarge your images. See the difference.</p>{output&&<small className="upscale-result-caption">{model?.name} · {factor}× · {output.width} × {output.height}</small>}</div>{output&&<div className="row"><button onClick={()=>actions.onEdit(output)}><Layers size={15}/> Edit</button><button className="primary" onClick={()=>void save()}><ArrowDownToLine size={15}/> Download</button></div>}</header>
    {(source || current&&isActive(current))&&<div className="comparison-card">{current&&isActive(current)?<GenerationMotion job={current} onCancel={()=>actions.onCancel?.(current)}/>:source&&output&&current?.status==='completed'?<Comparison key={output.id} before={source.url} after={output.url}/>:source&&<div className="comparison-empty"><img src={source.url} alt="Image ready for upscaling"/><span className="ready-to-enhance">Original · Ready to enhance</span></div>}</div>}
    {current?.status==='failed'&&<p className="error-text">{current.error}</p>}
    {history.some(j=>j.id!==current?.id||!isActive(j))&&<><div className="section-title"><h2>Enhanced images <span>{history.length}</span></h2></div><ResultGrid jobs={history.filter(j=>j.id!==current?.id||!isActive(j))} {...actions} onSelect={job=>{const asset=actions.assets.find(a=>a.id===sourceId(job));if(asset){onSource(asset);setModelId(job.payload.model);setFactor(jobFactor(job));setSelected(job.id);requestAnimationFrame(()=>workspace.current?.scrollTo({top:0,behavior:'smooth'}));}else actions.onError('Restore the original image from Trash to compare this result.');}}/></>}
  </section></div>;
}
