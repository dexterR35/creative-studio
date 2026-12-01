import { GenerationLayout, GenerationResultsHeading, SourceImagePreview } from './GenerationLayout';
import { useRef, useState } from 'react';
import { ArrowDownToLine, ArrowRight, Layers, Maximize2 } from 'lucide-react';
import { api, Asset, download, Job, json, Model, upload } from './api';
import { GenerationMotion, isActive } from './GenerationMotion';
import { ResultActions, ResultGrid } from './ResultGrid';
import type { StudioTool } from './ToolSwitcher';
import { ModelPicker } from './ModelPicker';
import { ImageDropzone } from './ImageDropzone';
import { useSubmissionGuard } from './useSubmissionGuard';
import { canvasBlob } from './editor-tools';
import { KandinskyControls, KandinskyMask, kandinskyDefaults } from './KandinskyUpscale';
import './KandinskyUpscale.css';

// Matches the shared ComfyUI adapter: 1536 px tiles with 256 px overlap.
const seedTiles=(length:number)=>length<=1536?1:Math.ceil((length-1536)/1280)+1;

function Comparison({before,after}: {before:string;after:string}) {
  const [position,setPosition]=useState(50);const [zoom,setZoom]=useState(1);
  return <><div className="image-comparison" data-testid="image-comparison"><div className="comparison-plane"><img src={after} alt="Enhanced image" style={{transform:`scale(${zoom})`}}/></div><div className="comparison-plane comparison-before" style={{clipPath:`inset(0 ${100-position}% 0 0)`}}><img src={before} alt="Original image" style={{transform:`scale(${zoom})`}}/></div><span className="compare-label before">Before</span><span className="compare-label after">After</span><div className="comparison-divider" style={{left:position+'%'}}><span>‹ ›</span></div><input type="range" min="0" max="100" value={position} aria-label="Before and after comparison" onChange={e=>setPosition(+e.target.value)}/></div><div className="comparison-zoom"><span>Zoom to inspect</span><input type="range" aria-label="Comparison zoom" min="1" max="3" step=".1" value={zoom} onChange={e=>setZoom(+e.target.value)}/><span>{Math.round(zoom*100)}%</span></div></>;
}

type Props=ResultActions&{jobs:Job[];models:Model[];source:Asset|null;onSource:(a:Asset|null)=>void;onRefresh:()=>Promise<void>;onModels:()=>void;onToolChange:(tool:StudioTool)=>void};
export function UpscaleStudio({jobs,models,source,onSource,onRefresh,onModels,onToolChange,...actions}:Props) {
  const [factor,setFactor]=useState<1|2|4>(2);const [selected,setSelected]=useState<string|null>(null);const submission=useSubmissionGuard();const busy=submission.disabled;const [importing,setImporting]=useState(false);
  const [modelId,setModelId]=useState('realesrgan-x4');const [seed,setSeed]=useState(42);const [color,setColor]=useState('lab');
  const [quality, setQuality] = useState(kandinskyDefaults);
  const [outside, setOutside] = useState(6);
  const [protect, setProtect] = useState(false);
  const [editingMask, setEditingMask] = useState(false);
  const [maskSource, setMaskSource] = useState<string | null>(null);
  const maskCanvas = useRef<HTMLCanvasElement>(null);
  const workspace=useRef<HTMLElement>(null);
  const history=jobs.filter(j=>j.type==='upscale').sort((a,b)=>b.created_at.localeCompare(a.created_at));
  const sourceId=(j:Job)=>(j.payload as unknown as {asset_id:string}).asset_id;
  const jobFactor=(j:Job)=>(j.payload as unknown as {factor?:1|2|4}).factor||2;
  const matchesSettings=(j:Job)=>sourceId(j)===source?.id&&j.payload.model===modelId&&jobFactor(j)===factor;
  const current=history.find(j=>j.id===selected&&matchesSettings(j))||history.find(matchesSettings);
  const output=actions.assets.find(a=>a.id===current?.result?.asset_id);
  const model=models.find(m=>m.id===modelId);const limit=model?.max_output_pixels||40_000_000;const isSeed=modelId.startsWith('seedvr2');const tooLarge=!!source&&source.width*source.height*factor**2>limit;
  const importFile=async(file?:File)=>{if(!file)return;setImporting(true);try{const asset=await upload(file,file.name);chooseSource(asset);await onRefresh();}catch(e){actions.onError((e as Error).message);}finally{setImporting(false);}};
  const kandinsky = modelId === 'kandinsky-imagesr';
  const painted = Boolean(source && maskSource === source.id);
  const active = isActive(current);
  const showMask = Boolean(kandinsky && source && protect && editingMask && !active);
  const needsMask = kandinsky && protect && !painted;

  function chooseSource(asset: Asset | null) {
    onSource(asset);
    setSelected(null);
    setEditingMask(false);
    if (source?.id !== asset?.id) setMaskSource(null);
  }

  function chooseModel(id: string) {
    const next = models.find(model => model.id === id);
    if (id !== modelId) setMaskSource(null);
    setModelId(id);
    setSelected(null);
    setEditingMask(false);
    if ((factor === 1 && id !== 'kandinsky-imagesr') ||
        (source && source.width * source.height * factor ** 2 > (next?.max_output_pixels || 40_000_000))) {
      setFactor(2);
    }
  }

  const submit = async () => {
    if (!source || importing || tooLarge || active || needsMask || !model?.runnable) return;
    await submission.run(async () => {
      setEditingMask(false);
      try {
        const protection = kandinsky && protect && maskCanvas.current
          ? await upload(await canvasBlob(maskCanvas.current), 'Kandinsky protection mask.png')
          : null;
        const options = kandinsky ? { kandinsky: {
          ...quality, creativity: protect ? outside : quality.creativity, protection_mask_id: protection?.id,
        } } : {};
        const job = await api<Job>('/upscales', json('POST', {
          asset_id: source.id, factor, model: modelId, seed, color_correction: color, ...options,
        }));
        setSelected(job.id);
        await onRefresh();
      } catch (error) {
        actions.onError((error as Error).message);
      }
    });
  };
  const save=async()=>{if(!output)return;try{const r=await fetch(output.url);if(!r.ok)throw new Error('Download failed.');download(await r.blob(),`enhanced-${factor}x-${output.id.slice(0,8)}.png`);}catch(e){actions.onError((e as Error).message);}};
  return <GenerationLayout tool="upscale" onToolChange={onToolChange} resultsRef={workspace} controls={<div className="upscale-controls"><ImageDropzone label="source image" busy={importing||busy} onFiles={files=>importFile(files[0])} onError={actions.onError} preview={source?{url:source.url,name:'Source for enhancement'}:undefined} onRemove={()=>chooseSource(null)}/>
    {source&&<div className="source-details"><strong>{source.name}</strong><span>{source.width} × {source.height} · Original</span></div>}
    <ModelPicker label="Enhancement model" models={models.filter(m=>m.task==='upscale')} value={modelId} onChange={chooseModel}/>
    <label>Scale<select aria-label="Upscale scale" value={factor} onChange={e=>{setFactor(+e.target.value as 1|2|4);setSelected(null);}}>{(kandinsky ? [1,2,4] : [2,4]).map(scale=><option key={scale} value={scale}>{scale}×{scale===1 ? " · Enhance" : ""}{source?` · ${source.width*scale} × ${source.height*scale}`:''}</option>)}</select></label>
    <div className="upscale-model"><Maximize2 size={17}/><div><strong>{model?.name||'Checking model…'}</strong><span>{model?.description||'Fast local enhancement · preserves composition'}</span></div></div>
    {source&&<div className="upscale-size"><span>{source.width} × {source.height}</span><ArrowRight size={13}/><strong>{source.width*factor} × {source.height*factor}</strong></div>}
    {tooLarge&&<p className="error-text">{factor===4&&source.width*source.height*4<=limit?`4× would be ${((source.width*4)*(source.height*4)/1e6).toFixed(1)} megapixels. This model goes up to ${(limit/1e6).toFixed(0)} megapixels here, so choose 2×.`:`This output exceeds the size limit for ${model?.name||"this model"}. Choose a lower scale or a smaller image.`}</p>}
    {isSeed&&<div className="seed-settings"><label>Color preservation<select value={color} onChange={e=>setColor(e.target.value)}><option value="lab">Keep source colors · LAB</option><option value="wavelet">Preserve broad tones · Wavelet</option><option value="adain">Match overall tint · AdaIN</option><option value="none">Use model colors</option></select></label><label>Restoration seed<input type="number" min="0" max="4294967295" required step="1" value={Number.isFinite(seed)?seed:''} onChange={e=>setSeed(e.target.valueAsNumber)}/></label><p className="upscale-help">SeedVR restores natural detail with diffusion. It can change fine textures and takes longer than sharpening models.{source&&source.width*source.height*factor**2>4_194_304?` Large outputs are restored in ${seedTiles(source.width*factor)*seedTiles(source.height*factor)} overlapping tiles, so this can take several minutes.`:""}</p></div>}
    {kandinsky && <KandinskyControls settings={quality} onChange={setQuality} protect={protect} outside={outside}
      onOutside={setOutside} attention={model?.upscale_options?.attention ?? []} canPaint={Boolean(source)}
      editing={showMask} painted={painted} busy={busy||active} onEdit={()=>setEditingMask(!editingMask)}
      onProtect={value=>{setProtect(value);setEditingMask(value && Boolean(source));}}/>}
    <div className="generate-submit">{!model?.runnable?<button className="primary full" onClick={onModels}>Set up upscaler</button>:<button className="primary full" disabled={!source||busy||active||tooLarge||importing||needsMask} onClick={()=>void submit()}><Maximize2 size={16}/>{busy?'Queuing…':`Upscale image · ${factor}×`}</button>}</div>
    <p className="upscale-help">Your original stays untouched. Drag the comparison line to inspect the enhanced result.</p>
  </div>}><GenerationResultsHeading title="Image Upscaler">{output&&<small className="upscale-result-caption">{model?.name} · {factor}× · {output.width} × {output.height}</small>}{output&&<div className="row"><button onClick={()=>actions.onEdit(output)}><Layers size={15}/> Edit</button><button className="primary" onClick={()=>void save()}><ArrowDownToLine size={15}/> Download</button></div>}</GenerationResultsHeading>
    {kandinsky && source && <KandinskyMask key={source.id} source={source} visible={showMask}
      canvas={maskCanvas} onPainted={value=>setMaskSource(value ? source.id : null)} onDone={()=>setEditingMask(false)}/>}
    {!showMask && (source || current&&active) && <div className="comparison-card">
      {current&&active ? <div className={kandinsky&&source ? 'kandinsky-progress' : undefined}>
        {kandinsky&&source&&<img src={source.url} alt=""/>}
        <GenerationMotion job={current} onCancel={()=>actions.onCancel?.(current)}/>
      </div> : source&&output&&current?.status==='completed'
        ? <Comparison key={output.id} before={source.url} after={output.url}/>
        : source && <SourceImagePreview url={source.url} alt="Image ready for upscaling" caption="Original · Ready to enhance"/>}
    </div>}
    {current?.status==='failed'&&<p className="error-text">{current.error}</p>}
    {history.some(j=>j.id!==current?.id||!isActive(j))&&<><div className="section-title"><h2>Enhanced images <span>{history.length}</span></h2></div><ResultGrid jobs={history.filter(j=>j.id!==current?.id||!isActive(j))} {...actions} onSelect={job=>{const asset=actions.assets.find(a=>a.id===sourceId(job));if(asset){chooseSource(asset);setModelId(job.payload.model);setFactor(jobFactor(job));setSelected(job.id);requestAnimationFrame(()=>workspace.current?.scrollTo({top:0,behavior:'smooth'}));}else actions.onError('Restore the original image from Trash to compare this result.');}}/></>}
  </GenerationLayout>;
}
