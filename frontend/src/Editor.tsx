import { VariationBatch, variationActive } from './FillVariations';
import { useImageCapabilities } from './useImageCapabilities';
import { imageModelDefaults } from './image-models';
import { useEffect,useRef,useState } from 'react';
import { Stage,Layer,Line,Rect,Ellipse,Transformer } from 'react-konva';
import Konva from 'konva';
import { ArrowDown,ArrowUp,Brush,Check,Copy,Download,Circle as EllipseIcon,Eraser,Eye,EyeOff,Frame,Grid2X2,Hand,ImagePlus,Lasso,Layers,Lock,Maximize,MousePointer2,Plus,Redo2,Save,Scan,SlidersHorizontal,Sparkles,Square,Trash2,Type,Undo2,Unlock,WandSparkles,X } from 'lucide-react';
import { api,Artboard,Asset,Model,download,Job,json,makeDocument,makeLayer,StudioDocument,StudioLayer,uid,upload } from './api';
import { useEditor } from './editor-store';
import { DocumentContent } from './EditorCanvas';
import { assetURL,canvasBlob,inverse,loadImage,maskedImage,normalized,Point,Selection,selectionCanvas,Tool } from './editor-tools';
import { EditorPanels,Panel } from './EditorPanels';
import { GenerationEmpty, GenerationLayout, GenerationResultsHeading } from './GenerationLayout';
import type { StudioTool } from './ToolSwitcher';
import './editor.css';
import { useSubmissionGuard } from './useSubmissionGuard';
type Pending={job:Job;layer:StudioLayer;documentId:string;operation:string;sourceId:string|null};
const active=(j:Job)=>['queued','running','cancelling'].includes(j.status);
const tools: {id:Tool; short:string; label:string; key:string; icon:typeof Brush}[] = [
 {id:'move',short:'Move',label:'Move and transform',key:'V',icon:MousePointer2},
 {id:'rect',short:'Select rectangle',label:'Rectangle selection',key:'M',icon:Scan},
 {id:'ellipse',short:'Select ellipse',label:'Ellipse selection',key:'O',icon:EllipseIcon},
 {id:'lasso',short:'Lasso',label:'Lasso selection',key:'L',icon:Lasso},
 {id:'brush',short:'Brush',label:'Paint brush',key:'B',icon:Brush},
 {id:'mask-hide',short:'Hide with mask',label:'Mask brush · hide',key:'E',icon:Eraser},
 {id:'mask-reveal',short:'Reveal mask',label:'Mask brush · reveal',key:'R',icon:Brush},
 {id:'hand',short:'Pan',label:'Hand / pan',key:'H',icon:Hand},
];
export function Editor({onError,onChanged,assets,models,onToolChange}:{onToolChange:(tool:StudioTool)=>void;onError:(s:string)=>void;onChanged:()=>void;assets:Asset[];models:Model[]}){
 const aiSubmission=useSubmissionGuard();
 const {document:doc,selected,select,edit,undo,redo,past,future,label,load}=useEditor();
 const stage=useRef<Konva.Stage>(null),overlay=useRef<Konva.Layer>(null),transformer=useRef<Konva.Transformer>(null),workspace=useRef<HTMLDivElement>(null),frame=useRef<HTMLDivElement>(null),scroll=useRef<HTMLDivElement>(null),fileInput=useRef<HTMLInputElement>(null);
 const [bounds,setBounds]=useState({width:800,height:650}),[zoom,setZoom]=useState(.65),[tool,setTool]=useState<Tool>('move'),[panel,setPanel]=useState<Panel>('Properties');
 const [selection,setSelection]=useState<Selection|null>(null),[stroke,setStroke]=useState<Point[]>([]),[brushSize,setBrushSize]=useState(35),[brushOpacity,setBrushOpacity]=useState(1),[color,setColor]=useState('#ead7a1'),[feather,setFeather]=useState(8),[grid,setGrid]=useState(false),[guides,setGuides]=useState(true),[boardId,setBoardId]=useState<string|null>(null);
 const [format,setFormat]=useState('png'),[scope,setScope]=useState('canvas'),[saveState,setSaveState]=useState('Saved locally'),[working,setWorking]=useState(false),[pending,setPending]=useState<Pending|null>(null);
 const [prompt,setPrompt]=useState('Add a leafy green plant, matching the surrounding perspective and lighting.'),[model,setModel]=useState('qwen21-full'),[strength,setStrength]=useState(.85),[bgVariant,setBgVariant]=useState('birefnet-hr'),[bgReady,setBgReady]=useState(false);
 const capabilities=useImageCapabilities(); const [references,setReferences]=useState<string[]>([]); const [referenceBusy,setReferenceBusy]=useState(false); const [variationCount,setVariationCount]=useState<1|3>(1); const [variations,setVariations]=useState<VariationBatch|null>(null);
 const drawing=useRef(false),points=useRef<Point[]>([]),pan=useRef<{x:number;y:number;left:number;top:number}|null>(null),saveChain=useRef(Promise.resolve()),lastDoc=useRef(doc);
 const current=doc?.layers.find(l=>l.id===selected),board=doc?.artboards?.find(b=>b.id===boardId);const busy=working||aiSubmission.disabled||referenceBusy||!!pending&&active(pending.job)||!!variations?.jobs.some(variationActive);
 const safe=(fn:()=>Promise<unknown>)=>{setWorking(true);void fn().catch(e=>onError(e.message||String(e))).finally(()=>setWorking(false));};
 const patch=(values:Partial<StudioLayer>,name='Update layer')=>{if(current?.locked)return;edit(name,d=>{const i=d.layers.findIndex(l=>l.id===selected);if(i>=0)d.layers[i]={...d.layers[i],...values};});};
 const fit=()=>{
  if(doc)setZoom(Math.max(.03,Math.min(1,(bounds.width-76)/doc.width,(bounds.height-76)/doc.height)));
 };
 const fitBoard=(selectedBoard:Artboard)=>{
  const next=Math.max(.03,Math.min(1,(bounds.width-76)/selectedBoard.width,(bounds.height-76)/selectedBoard.height));
  setZoom(next);
  requestAnimationFrame(()=>{
   const canvas=frame.current,viewport=scroll.current;
   if(!canvas||!viewport)return;
   viewport.scrollTo({left:canvas.offsetLeft+(selectedBoard.x+selectedBoard.width/2)*next-viewport.clientWidth/2,
                      top:canvas.offsetTop+(selectedBoard.y+selectedBoard.height/2)*next-viewport.clientHeight/2});
  });
 };
 const activateBoard=(id:string|null)=>{
  setBoardId(id);
  select(null);
  setSelection(null);
  setPanel('Artboards');
 };
 const persist=(snapshot:StudioDocument)=>{setSaveState('Saving…');const task=saveChain.current.catch(()=>{}).then(async()=>{await api('/documents/'+snapshot.id,json('PATCH',snapshot));});saveChain.current=task;return task.then(()=>setSaveState('Saved locally')).catch(e=>{setSaveState('Save failed');onError(e.message);throw e;});};
 useEffect(()=>{if(!workspace.current)return;const o=new ResizeObserver(([e])=>setBounds({width:e.contentRect.width,height:e.contentRect.height}));o.observe(workspace.current);return()=>o.disconnect();},[!!doc]);
 useEffect(fit,[doc?.id,doc?.width,doc?.height,bounds.width,bounds.height]);
 useEffect(()=>{if(boardId&&!board)setBoardId(null);},[boardId,board?.id]);
 useEffect(()=>{setSelection(null);setVariations(null);setReferences([]);setBoardId(doc?.layers.find(l=>l.id===selected)?.artboard_id||null);},[doc?.id]);
 useEffect(()=>{void api<{runtime_available:boolean;variants:{id:string;installed:boolean}[]}>('/editing/background-models').then(r=>setBgReady(r.runtime_available&&r.variants.some(v=>v.installed))).catch(()=>{});},[]);
 useEffect(()=>{lastDoc.current=doc;if(!doc)return;setSaveState('Unsaved changes');const t=setTimeout(()=>void persist(doc).catch(()=>{}),650);return()=>clearTimeout(t);},[doc]);
 useEffect(()=>()=>{if(lastDoc.current)void persist(lastDoc.current).catch(()=>{});},[]);
 useEffect(()=>{const n=selected?stage.current?.findOne('#'+selected):null;transformer.current?.nodes(n&&!current?.locked&&tool==='move'?[n]:[]);},[selected,doc,tool]);
 useEffect(()=>{if(!pending||!active(pending.job))return;let live=true,fetching=false;const timer=setInterval(()=>{if(fetching)return;fetching=true;void api<Job>('/jobs/'+pending.job.id).then(async job=>{if(!live)return;if(job.status==='completed'&&job.result?.asset_id){live=false;clearInterval(timer);const assets=await api<Asset[]>('/assets');const a=assets.find(a=>a.id===job.result!.asset_id);if(!a)throw new Error('Result asset was not found.');const result=makeLayer('image',{...structuredClone(pending.layer),id:uid(),locked:false,visible:true,name:(pending.operation==='background'?'Subject · ':pending.operation==='inpaint'?'Generative fill · ':'Variation · ')+pending.layer.name,asset_id:job.result.source_asset_id||a.id,mask_id:job.result.mask_id||null,mask_enabled:true,mask_feather:0});if(useEditor.getState().document?.id===pending.documentId){edit(pending.operation==='background'?'Remove background · BiRefNet':'Add AI result layer',d=>{if(pending.operation==='background'){const base=d.layers.find(l=>l.id===pending.sourceId);if(base)base.visible=false;}d.layers.push(result);});select(result.id);setBoardId(result.artboard_id||null);setTool('move');setPanel(result.mask_id?'Masks':'Properties');}setPending({...pending,job});onChanged();}else{setPending({...pending,job});if(job.error)onError(job.error);}}).catch(e=>onError(e.message)).finally(()=>{fetching=false;});},800);return()=>{live=false;clearInterval(timer);};},[pending?.job.id,pending?.job.status]);
 useEffect(()=>{if(!variations?.jobs.some(variationActive))return;let live=true,fetching=false;let previous=variations.jobs;const ids=variations.jobs.map(job=>job.id);const timer=setInterval(()=>{if(fetching)return;fetching=true;void Promise.all(ids.map(id=>api<Job>('/jobs/'+id))).then(jobs=>{if(!live)return;const finished=jobs.some((job,index)=>!variationActive(job)&&variationActive(previous[index]));setVariations(old=>old&&old.jobs[0]?.id===ids[0]?{...old,jobs}:old);if(finished)onChanged();previous=jobs;}).catch(error=>{if(live)onError(error.message);}).finally(()=>{fetching=false;});},900);return()=>{live=false;clearInterval(timer);};},[variations?.jobs[0]?.id,variations?.jobs.some(variationActive)]);
 const remove=()=>{if(current&&!current.locked){edit('Delete layer',d=>{d.layers=d.layers.filter(l=>l.id!==current.id);});select(null);}};
 useEffect(()=>{const key=(e:KeyboardEvent)=>{if((e.target as HTMLElement).matches('input,textarea,select,[contenteditable]'))return;if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='z'){e.preventDefault();e.shiftKey?redo():undo();return;}if(e.key==='Escape'){setSelection(null);}if(e.key==='Delete'){e.preventDefault();remove();}if(!e.ctrlKey&&!e.metaKey){const t=tools.find(t=>t.key.toLowerCase()===e.key.toLowerCase());if(t){setTool(t.id);if(t.id==='mask-hide'||t.id==='mask-reveal')setPanel('Masks');}}};window.addEventListener('keydown',key);return()=>window.removeEventListener('keydown',key);},[current]);
 const create=async()=>{load(await api<StudioDocument>('/documents',json('POST',makeDocument())));onChanged();};
 if(!doc)return <GenerationLayout tool="edit" onToolChange={onToolChange} controls={
  <div className="generate-submit"><button type="button" className="primary full" onClick={()=>safe(create)}><Plus size={16}/> Create a canvas</button></div>
 }>
  <GenerationResultsHeading title="Canvas"/>
  <GenerationEmpty icon={Layers} title="Create a canvas">Compose with layers, refine masks, or generate an edit.</GenerationEmpty>
 </GenerationLayout>;
 const add=(type:'text'|'shape')=>{const l=makeLayer(type,{artboard_id:boardId,transform:{x:(board?.x||0)+40,y:(board?.y||0)+40,scale_x:1,scale_y:1,rotation:0}});edit('Add '+type,d=>{d.layers.push(l);});select(l.id);setTool('move');setPanel('Properties');};
 const choose=(id:string)=>{select(id);setBoardId(doc.layers.find(l=>l.id===id)?.artboard_id||null);};
 const importFile=async(file?:File)=>{if(!file)return;const a=await upload(file,file.name);const l=makeLayer('image',{name:a.name,asset_id:a.id,width:a.width,height:a.height,artboard_id:boardId,transform:{x:board?.x||0,y:board?.y||0,scale_x:1,scale_y:1,rotation:0}});edit('Import image',d=>{d.layers.push(l);});select(l.id);setTool('move');onChanged();};
 const duplicate=()=>{if(current){const l={...structuredClone(current),id:uid(),name:current.name+' copy',locked:false};edit('Duplicate layer',d=>{d.layers.push(l);});select(l.id);}};
 const reorder=(n:number)=>edit('Reorder layer',d=>{const i=d.layers.findIndex(l=>l.id===selected),j=i+n;if(i>=0&&j>=0&&j<d.layers.length)[d.layers[i],d.layers[j]]=[d.layers[j],d.layers[i]];});
 const transformed=(l:StudioLayer,n:Konva.Node)=>edit('Transform '+l.name,d=>{d.layers.find(x=>x.id===l.id)!.transform={x:n.x(),y:n.y(),scale_x:n.scaleX(),scale_y:n.scaleY(),rotation:n.rotation()};});
 const render=(artboard=false)=>{const area=artboard&&board?board:{x:0,y:0,width:doc.width,height:doc.height};overlay.current?.hide();try{return stage.current!.toCanvas({x:area.x*zoom,y:area.y*zoom,width:area.width*zoom,height:area.height*zoom,pixelRatio:1/zoom});}finally{overlay.current?.show();}};
 const nativeSave=async()=>{await persist(doc);const r=await fetch(`/api/v1/documents/${doc.id}/save`,{method:'POST'});if(!r.ok)throw new Error('Project save failed.');download(await r.blob(),doc.name+'.aics');};
 const exportImage=async(activeBoard=scope==='artboard')=>{await persist(doc);const body=new FormData();body.append('file',await canvasBlob(render(activeBoard)),'render.png');const r=await fetch(`/api/v1/documents/${doc.id}/export?format=${format}`,{method:'POST',body});if(!r.ok)throw new Error('Export failed: '+await r.text());download(await r.blob(),(activeBoard&&board?board.name:doc.name)+'.'+format);};
 const addMask=async()=>{if(current?.type!=='image'||current.locked)return;const c=document.createElement('canvas');c.width=current.width;c.height=current.height;const ctx=c.getContext('2d')!;ctx.fillStyle='white';ctx.fillRect(0,0,c.width,c.height);const a=await upload(await canvasBlob(c),'mask.png');patch({mask_id:a.id,mask_enabled:true},'Add white layer mask');setPanel('Masks');onChanged();};
 const selectionMask=async(reveal:boolean)=>{if(!selection||current?.type!=='image'||current.locked)return;const im=await loadImage(assetURL(current.asset_id!));const c=selectionCanvas(im.width,im.height,selection,current.transform,current.width,current.height),ctx=c.getContext('2d')!;const area=ctx.getImageData(0,0,c.width,c.height);ctx.fillStyle='white';ctx.fillRect(0,0,c.width,c.height);if(current.mask_id)ctx.drawImage(await loadImage(assetURL(current.mask_id)),0,0,c.width,c.height);const mask=ctx.getImageData(0,0,c.width,c.height);for(let i=0;i<mask.data.length;i+=4)if(area.data[i]>127)mask.data[i]=mask.data[i+1]=mask.data[i+2]=reveal?255:0;ctx.putImageData(mask,0,0);const a=await upload(await canvasBlob(c),'selection-mask.png');patch({mask_id:a.id,mask_enabled:true},reveal?'Reveal selection':'Hide selection');setPanel('Masks');onChanged();};
 const refine=async(operation:string)=>{if(!current?.mask_id||current.locked)return;const a=await api<Asset>('/masks/refine',json('POST',{asset_id:current.mask_id,operation,amount:feather}));patch({mask_id:a.id},'Refine mask · '+operation);onChanged();};
 const applyMask=async()=>{if(!current?.mask_id||current.locked)return;const im=await maskedImage(current),c=document.createElement('canvas');c.width=im.width;c.height=im.height;c.getContext('2d')!.drawImage(im,0,0);const a=await upload(await canvasBlob(c),'applied-mask.png');const copy={...structuredClone(current),id:uid(),name:(current.name+' · applied mask').slice(0,150),asset_id:a.id,mask_id:null,mask_feather:0,visible:true};edit('Apply mask to new layer',d=>{const original=d.layers.find(l=>l.id===current.id);if(original)original.visible=false;d.layers.push(copy);});select(copy.id);onChanged();};
 const background=async()=>{if(current?.type!=='image'||current.locked)return;const job=await api<Job>('/editing/remove-background',json('POST',{asset_id:current.asset_id,variant:bgVariant,resolution:1024}));setPending({job,layer:structuredClone(current),documentId:doc.id,operation:'background',sourceId:current.id});setPanel('AI Tools');};
 const generate=async(operation:'inpaint'|'image-to-image',removeObject=false)=>{
  if(!capabilities.variations)throw new Error('Restart Studio to enable image references and variation choices.');
  if(operation==='inpaint'&&!selection)throw new Error('Make a selection first.');
  if(!models.find(item=>item.id===model)?.runnable)throw new Error('Install the selected editing model in Model Manager first.');
  const area=board||{x:0,y:0,width:doc.width,height:doc.height};
  const source=await upload(await canvasBlob(render(!!board)),'composition.png');
  let maskId:null|string=null;
  if(selection&&operation==='inpaint'){const c=selectionCanvas(area.width,area.height,selection,{x:area.x,y:area.y,scale_x:1,scale_y:1,rotation:0});maskId=(await upload(await canvasBlob(c),'fill-selection.png')).id;}
  const factor=Math.min(1,1024/Math.max(area.width,area.height));
  const response=await api<{jobs:Job[]}>('/editing/variations',json('POST',{model,prompt:removeObject?'Remove the selected object and reconstruct the background naturally, matching the surrounding scene, lighting and texture.':prompt,negative_prompt:'',width:Math.max(256,Math.round(area.width*factor/64)*64),height:Math.max(256,Math.round(area.height*factor/64)*64),...imageModelDefaults(model),seed:-1,asset_id:source.id,mask_id:maskId,reference_ids:references,operation,strength,feather,factor:2,variations:variationCount}));
  const layer=makeLayer('image',{name:board?.name||doc.name,width:area.width,height:area.height,artboard_id:board?.id||null,transform:{x:area.x,y:area.y,scale_x:1,scale_y:1,rotation:0}});
  setVariations({jobs:response.jobs,layer,documentId:doc.id,sourceUrl:source.url,operation});setSelection(null);setPanel('AI Tools');onChanged();
 };
 const chooseVariation=(job:Job)=>{
  if(!variations||!job.result?.asset_id||useEditor.getState().document?.id!==variations.documentId)return;
  const id=variations.appliedLayerId||uid();
  const layer=makeLayer('image',{...structuredClone(variations.layer),id,locked:false,visible:true,name:(variations.operation==='inpaint'?'Generative fill · ':'Variation · ')+variations.layer.name,asset_id:job.result.source_asset_id||job.result.asset_id,mask_id:job.result.mask_id||null,mask_enabled:true,mask_feather:0});
  edit('Choose AI variation',draft=>{const index=draft.layers.findIndex(item=>item.id===id);if(index>=0)draft.layers[index]=layer;else draft.layers.push(layer);});
  select(id);setBoardId(layer.artboard_id||null);setTool('move');setVariations(old=>old?{...old,appliedLayerId:id,selectedJobId:job.id}:old);
 };
 const removeVariation=()=>{if(!variations?.appliedLayerId||useEditor.getState().document?.id!==variations.documentId)return;edit('Remove AI result',draft=>{draft.layers=draft.layers.filter(layer=>layer.id!==variations.appliedLayerId);});select(null);setVariations(old=>old?{...old,selectedJobId:undefined}:old);};
 const cancelVariations=async()=>{if(!variations)return;const results=await Promise.allSettled(variations.jobs.filter(variationActive).map(job=>api('/jobs/'+job.id+'/cancel',json('POST'))));const failed=results.find(result=>result.status==='rejected');if(failed&&failed.status==='rejected')throw failed.reason;};
 const addBoard=()=>{const first:Artboard={id:uid(),name:'Artboard 1',x:0,y:0,width:doc.width,height:doc.height,background:null};const existing=doc.artboards?.length?doc.artboards:[first];if(existing.length>=30){onError('A document can contain up to 30 artboards.');return;}const x=Math.max(...existing.map(b=>b.x+b.width))+64,width=board?.width||doc.width,height=board?.height||doc.height;if(x+width>8192||(x+width)*Math.max(doc.height,height)>40_000_000){onError('Reduce the artboard dimensions before adding another board.');return;}const b:Artboard={id:uid(),name:'Artboard '+(existing.length+1),x,y:0,width,height,background:null};edit('Add artboard',d=>{if(!d.artboards?.length)d.layers.forEach(l=>{l.artboard_id=first.id;});d.artboards=[...existing,b];d.width=x+width;d.height=Math.max(d.height,height);});activateBoard(b.id);};
 const updateBoard=(values:Partial<Artboard>)=>{
  if(!board)return;
  const next={...board,...values};
  const width=Math.max(doc.width,next.x+next.width),height=Math.max(doc.height,next.y+next.height);
  if(width>8192||height>8192||width*height>40_000_000){onError('Artboard would exceed the maximum canvas size.');return;}
  const dx=next.x-board.x,dy=next.y-board.y;
  edit('Update artboard',d=>{
   d.artboards=d.artboards!.map(item=>item.id===board.id?next:item);
   if(dx||dy)d.layers.forEach(layer=>{
    if(layer.artboard_id===board.id){
     layer.transform.x+=dx;
     layer.transform.y+=dy;
    }
   });
   d.width=width;
   d.height=height;
  });
 };

 const finishStroke=async(path:Point[])=>{if(!path.length)return;const masking=tool==='mask-hide'||tool==='mask-reveal';if(masking&&(current?.type!=='image'||current.locked))return;const existing=!masking&&current?.type==='image'&&current.name==='Paint layer'&&!current.locked;const c=document.createElement('canvas');if(masking){const im=await loadImage(assetURL(current!.asset_id!));c.width=im.width;c.height=im.height;}else{c.width=existing?current!.width:doc.width;c.height=existing?current!.height:doc.height;}const ctx=c.getContext('2d')!;if(masking){ctx.fillStyle='white';ctx.fillRect(0,0,c.width,c.height);if(current!.mask_id)ctx.drawImage(await loadImage(assetURL(current!.mask_id)),0,0,c.width,c.height);}else if(existing)ctx.drawImage(await loadImage(assetURL(current!.asset_id!)),0,0,c.width,c.height);if(masking||existing){ctx.scale(c.width/current!.width,c.height/current!.height);const m=inverse(current!.transform);ctx.transform(m.a,m.b,m.c,m.d,m.e,m.f);}ctx.strokeStyle=masking?(tool==='mask-hide'?'black':'white'):color;ctx.globalAlpha=brushOpacity;ctx.lineWidth=brushSize;ctx.lineCap='round';ctx.lineJoin='round';ctx.beginPath();ctx.moveTo(path[0].x,path[0].y);path.slice(1).forEach(p=>ctx.lineTo(p.x,p.y));if(path.length===1)ctx.lineTo(path[0].x+.01,path[0].y);ctx.stroke();const a=await upload(await canvasBlob(c),masking?'painted-mask.png':'paint.png');if(masking)patch({mask_id:a.id,mask_enabled:true},tool==='mask-hide'?'Paint mask · hide':'Paint mask · reveal');else if(existing)patch({asset_id:a.id},'Paint brush stroke');else{const l=makeLayer('image',{name:'Paint layer',asset_id:a.id,width:c.width,height:c.height,artboard_id:boardId});edit('Add paint layer',d=>{d.layers.push(l);});select(l.id);}onChanged();};
 const down=(e:Konva.KonvaEventObject<PointerEvent>)=>{if(busy)return;if(tool==='hand'){if(scroll.current)pan.current={x:e.evt.clientX,y:e.evt.clientY,left:scroll.current.scrollLeft,top:scroll.current.scrollTop};return;}const p=stage.current!.getRelativePointerPosition();if(!p)return;if(['rect','ellipse','lasso'].includes(tool)){drawing.current=true;points.current=[p];setSelection({kind:tool as Selection['kind'],x:p.x,y:p.y,width:0,height:0,points:[p],inverted:false});}else if(['brush','mask-hide','mask-reveal'].includes(tool)){if(tool!=='brush'&&(current?.type!=='image'||current.locked)){onError('Select an unlocked image layer to paint its mask.');return;}drawing.current=true;points.current=[p];setStroke([p]);}else if(e.target===e.target.getStage())select(null);if(drawing.current)(e.evt.target as HTMLElement).setPointerCapture?.(e.evt.pointerId);};
 const move=(e:Konva.KonvaEventObject<PointerEvent>)=>{if(pan.current&&scroll.current){scroll.current.scrollLeft=pan.current.left+pan.current.x-e.evt.clientX;scroll.current.scrollTop=pan.current.top+pan.current.y-e.evt.clientY;return;}if(!drawing.current)return;const p=stage.current!.getRelativePointerPosition();if(!p)return;points.current.push(p);if(['rect','ellipse','lasso'].includes(tool))setSelection(s=>s?{...s,width:p.x-s.x,height:p.y-s.y,points:tool==='lasso'?[...points.current]:s.points}:null);else setStroke([...points.current]);};
 const up=()=>{pan.current=null;if(!drawing.current)return;drawing.current=false;if(['brush','mask-hide','mask-reveal'].includes(tool)){const path=[...points.current];setStroke([]);safe(()=>finishStroke(path));}};
 const chooseTool=(id:Tool)=>{
  setTool(id);
  if(id==='mask-hide'||id==='mask-reveal')setPanel('Masks');
 };
 const selectAll=()=>setSelection({kind:'rect',x:board?.x||0,y:board?.y||0,width:board?.width||doc.width,height:board?.height||doc.height,points:[],inverted:false});
 const appliedVariation=doc.layers.find(layer=>layer.id===variations?.appliedLayerId);
 const variationView=variations?{...variations,appliedLayerId:appliedVariation?.id,selectedJobId:appliedVariation?variations.jobs.find(job=>job.result&&(job.result.source_asset_id||job.result.asset_id)===appliedVariation.asset_id&&(job.result.mask_id||null)===(appliedVariation.mask_id||null))?.id:undefined}:null;
 const s=selection?normalized(selection):null;
 const paintTool=['brush','mask-hide','mask-reveal'].includes(tool);
 const imageLayer=current?.type==='image'&&!current.locked;
 const runBackground=()=>{if(!busy&&imageLayer&&bgReady)safe(()=>aiSubmission.run(background));};
 const runRemoveObject=()=>{
  if(busy)return;
  setPanel('AI Tools');
  if(!s){setTool('rect');return;}
  if(capabilities.variations&&models.some(item=>item.id===model&&item.runnable))
   safe(()=>aiSubmission.run(()=>generate('inpaint',true)));
 };
 return <div className="ps-editor">
  <header className="ps-documentbar">
   <div className="ps-document-tab">
    <Layers size={16} aria-hidden="true"/>
    <input aria-label="Document name" maxLength={150} value={doc.name} onChange={e=>edit('Rename document',d=>{d.name=e.target.value;})}/>
    <small role="status">{saveState}</small>
   </div>
   <div className="ps-document-actions">
    <button aria-label="Undo" title="Undo (Ctrl+Z)" disabled={!past.length} onClick={undo}><Undo2 size={15}/></button>
    <button aria-label="Redo" title="Redo (Ctrl+Shift+Z)" disabled={!future.length} onClick={redo}><Redo2 size={15}/></button>
    <button onClick={()=>safe(nativeSave)}><Save size={14}/> Save project</button>
    <select aria-label="Export scope" value={scope} onChange={e=>setScope(e.target.value)}><option value="canvas">Canvas</option><option value="artboard" disabled={!board}>Artboard</option></select>
    <select aria-label="Export format" value={format} onChange={e=>setFormat(e.target.value)}>{['png','jpeg','webp','tiff'].map(f=><option key={f}>{f}</option>)}</select>
    <button className="primary" onClick={()=>safe(()=>exportImage())}><Download size={14}/> Export</button>
   </div>
  </header>
  <div className="ps-body">
   <nav className="ps-toolbar" aria-label="Editing tools">
    <div className="ps-tool-group" role="group" aria-label="Create">
     <button onClick={()=>fileInput.current?.click()}><ImagePlus size={16}/> Import image</button>
     <button onClick={()=>add('text')}><Type size={16}/> Text</button>
     <button onClick={()=>add('shape')}><Square size={16}/> Rectangle</button>
     <button onClick={addBoard}><Frame size={16}/> New artboard</button>
    </div>
    <div className="ps-tool-group" role="group" aria-label="Canvas tools">
     {tools.map(({id,short,label,key,icon:Icon})=><button key={id} aria-label={label} title={`${label} (${key})`}
       aria-pressed={tool===id} disabled={(id==='mask-hide'||id==='mask-reveal')&&(!imageLayer||busy)} onClick={()=>chooseTool(id)}><Icon size={16}/>
       {short}
     </button>)}
    </div>
    <div className="ps-tool-group" role="group" aria-label="Image actions">
     <button aria-pressed={panel==='Adjustments'} onClick={()=>setPanel('Adjustments')}><SlidersHorizontal size={16}/> Adjustments</button>
     <button aria-pressed={panel==='Masks'} onClick={()=>setPanel('Masks')}><Scan size={16}/> Layer masks</button>
     <button aria-pressed={panel==='AI Tools'} onClick={()=>setPanel('AI Tools')}><Sparkles size={16}/> AI edit</button>
     <button disabled={busy||!imageLayer||!bgReady} onClick={runBackground}><WandSparkles size={16}/> Remove background</button>
     <button disabled={busy} onClick={runRemoveObject}><Eraser size={16}/> Remove object</button>
    </div>
   </nav>
   <div className="ps-canvas-column">
    <div className="ps-canvas-controls">
     <div className="ps-board-strip" role="group" aria-label="Canvas artboards">
      <button aria-pressed={!board} onClick={()=>activateBoard(null)}><Square size={13}/> Canvas</button>
      {doc.artboards?.map(item=><button key={item.id} aria-pressed={boardId===item.id} onClick={()=>activateBoard(item.id)}
        onDoubleClick={()=>fitBoard(item)} title={`${item.name} · ${item.width} × ${item.height}`}><Frame size={13}/> {item.name}</button>)}
     </div>
     <button onClick={()=>board?fitBoard(board):fit()}><Maximize size={14}/> {board?'Fit artboard':'Fit canvas'}</button>
    </div>
    <div className="ps-options">
     <strong>{tools.find(item=>item.id===tool)?.label}</strong>
     {paintTool&&<>
      <label>Size <input aria-label="Brush size" type="number" min="1" max="500" value={brushSize} onChange={e=>setBrushSize(Math.max(1,Math.min(500,+e.target.value)))}/> px</label>
      <label>Opacity <input aria-label="Brush opacity" type="range" min=".05" max="1" step=".05" value={brushOpacity} onChange={e=>setBrushOpacity(+e.target.value)}/>{Math.round(brushOpacity*100)}%</label>
      {tool==='brush'&&<input aria-label="Foreground color" type="color" value={color} onChange={e=>setColor(e.target.value)}/>}
     </>}
     <div className="ps-options-actions">
      <button onClick={selectAll}>Select all</button>
      <button disabled={!s} onClick={()=>setSelection(v=>v?{...v,inverted:!v.inverted}:null)}>Invert</button>
      <button disabled={!s} onClick={()=>setSelection(null)}>Deselect</button>
      <button aria-pressed={grid} onClick={()=>setGrid(!grid)}><Grid2X2 size={13}/> Grid</button>
      <button aria-pressed={guides} onClick={()=>setGuides(!guides)}>Guides</button>
     </div>
    </div>
 <div className="ps-canvas-workspace" ref={workspace}><div className={'ps-canvas-scroll tool-'+tool} ref={scroll} onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();safe(()=>importFile(e.dataTransfer.files[0]));}}><div className="ps-canvas-frame" ref={frame} style={{width:doc.width*zoom,height:doc.height*zoom}}>{guides&&<><div className="ps-ruler horizontal">{Array.from({length:Math.min(80,Math.ceil(doc.width/128))},(_,i)=><span key={i} style={{left:i*128*zoom}}>{i*128}</span>)}</div><div className="ps-ruler vertical">{Array.from({length:Math.min(80,Math.ceil(doc.height/128))},(_,i)=><span key={i} style={{top:i*128*zoom}}>{i*128}</span>)}</div></>}<div className="ps-paper"><Stage ref={stage} width={doc.width*zoom} height={doc.height*zoom} scaleX={zoom} scaleY={zoom} onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}><Layer listening={tool==='move'}><DocumentContent doc={doc} onSelect={choose} onTransform={transformed}/></Layer><Layer ref={overlay} listening={tool==='move'}>{grid&&<>{Array.from({length:Math.min(100,Math.ceil(doc.width/128))},(_,i)=><Line listening={false} key={'x'+i} points={[i*128,0,i*128,doc.height]} stroke="#afafaf2a" strokeWidth={1/zoom}/>)}{Array.from({length:Math.min(100,Math.ceil(doc.height/128))},(_,i)=><Line listening={false} key={'y'+i} points={[0,i*128,doc.width,i*128]} stroke="#afafaf2a" strokeWidth={1/zoom}/>)}</>}{doc.artboards?.map(b=>(guides||boardId===b.id)&&<Rect key={b.id} listening={false} x={b.x} y={b.y} width={b.width} height={b.height}
 stroke={boardId===b.id?'#d96cab':'#717171'} strokeWidth={1.5/zoom} dash={boardId===b.id?undefined:[5/zoom,4/zoom]}/>)}{s&&(s.kind==='ellipse'?<Ellipse listening={false} x={s.x+s.width/2} y={s.y+s.height/2} radiusX={s.width/2} radiusY={s.height/2} stroke="#e3e3e3" strokeWidth={1/zoom} dash={[5/zoom,4/zoom]} fill="#9f9f9f18"/>:s.kind==='lasso'?<Line listening={false} points={s.points.flatMap(p=>[p.x,p.y])} closed stroke="#e3e3e3" strokeWidth={1/zoom} dash={[5/zoom,4/zoom]} fill="#9f9f9f18"/>:<Rect listening={false} x={s.x} y={s.y} width={s.width} height={s.height} stroke="#e3e3e3" strokeWidth={1/zoom} dash={[5/zoom,4/zoom]} fill="#9f9f9f18"/>)}{stroke.length>0&&<Line points={stroke.flatMap(p=>[p.x,p.y])} stroke={tool==='brush'?color:tool==='mask-hide'?'#af1c7a':'#85d2b1'} strokeWidth={brushSize} lineCap="round" lineJoin="round" opacity={brushOpacity*.7}/>}<Transformer ref={transformer} anchorSize={7} anchorFill="#d9d9d9" anchorStroke="#868686" borderStroke="#a1a1a1" boundBoxFunc={(old,box)=>Math.abs(box.width)<4||Math.abs(box.height)<4?old:box}/></Layer></Stage></div>
 {doc.artboards?.map(item=><button className="ps-board-label" aria-label={'Select '+item.name+' on canvas'} aria-pressed={boardId===item.id} key={item.id}
  style={{left:item.x*zoom,top:item.y*zoom,maxWidth:Math.max(55,item.width*zoom)}} onClick={()=>activateBoard(item.id)}
  onDoubleClick={()=>fitBoard(item)}><Frame size={12}/><span>{item.name}</span></button>)}
 </div></div>
 {(s||busy||pending)&&<div className="ps-context-bar">{busy?<><span className="ps-pulse"/><span>{pending&&active(pending.job)?pending.job.stage:'Applying changes…'}</span>{pending&&active(pending.job)&&<button onClick={()=>safe(async()=>{await api('/jobs/'+pending.job.id+'/cancel',json('POST'));})}>Cancel</button>}</>:s?<><span><Scan size={14}/> Selection active</span><button className="primary" onClick={()=>setPanel('AI Tools')}><Sparkles size={14}/> Generative fill</button><button disabled={current?.type!=='image'||current.locked} onClick={()=>safe(()=>selectionMask(false))}>Hide with mask</button><button onClick={()=>setSelection(v=>v?{...v,inverted:!v.inverted}:null)}>Invert</button><button aria-label="Deselect selection" onClick={()=>setSelection(null)}><X size={13}/></button></>:<><Check size={15}/><span>{pending?.job.status==='completed'?'Result added as an editable layer':pending?.job.stage}</span><button aria-label="Dismiss result" onClick={()=>setPending(null)}><X size={13}/></button></>}</div>}
 <div className="ps-statusbar"><span>{doc.width} × {doc.height} px</span><span>{doc.layers.length} layers</span><span className="ps-spacer"/>{board&&<span>{board.name}</span>}<button aria-label="Zoom out" onClick={()=>setZoom(z=>Math.max(.03,z/1.2))}>−</button><input aria-label="Canvas zoom" type="number" min="3" max="300" value={Math.round(zoom*100)} onChange={e=>setZoom(Math.max(.03,Math.min(3,+e.target.value/100)))}/><span>%</span><button aria-label="Zoom in" onClick={()=>setZoom(z=>Math.min(3,z*1.2))}>+</button></div></div>
   </div>
 <aside className="ps-panels" aria-label="Layers and inspector"><section className="ps-layers-panel"><div className="ps-section-head"><span><Layers size={14}/> Layers</span><small>{doc.layers.length}</small><button aria-label="Add image layer" title="Add image layer" onClick={()=>fileInput.current?.click()}><Plus size={15}/></button></div>{current&&<div className="ps-layer-mix"><select aria-label="Layer blend mode" disabled={current.locked} value={current.blend_mode} onChange={e=>patch({blend_mode:e.target.value as GlobalCompositeOperation},'Change blend mode')}>{['source-over','multiply','screen','overlay','darken','lighten','difference','soft-light','hard-light','color-dodge','color-burn','lighter'].map(x=><option key={x} value={x}>{x==='source-over'?'Normal':x}</option>)}</select><label>Opacity<input aria-label="Layer opacity" type="number" min="0" max="100" disabled={current.locked} value={Math.round(current.opacity*100)} onChange={e=>patch({opacity:Math.max(0,Math.min(1,+e.target.value/100))},'Change opacity')}/>%</label></div>}<div className="ps-layer-list">{[...doc.layers].reverse().map(item=><div className={'ps-layer-row '+(selected===item.id?'selected':'')} key={item.id}><button aria-label={(item.visible?'Hide ':'Show ')+item.name} className="ps-eye" onClick={()=>edit('Toggle visibility',d=>{const l=d.layers.find(l=>l.id===item.id)!;l.visible=!l.visible;})}>{item.visible?<Eye size={14}/>:<EyeOff size={14}/>}</button><button className="ps-layer-select" onClick={()=>choose(item.id)}><span className="ps-thumbnail">{item.asset_id?<img src={assetURL(item.asset_id)} alt=""/>:item.type==='text'?<Type size={18}/>:<Square size={18}/>}</span><span className="ps-layer-title"><strong>{item.name}</strong><small>{item.artboard_id?doc.artboards?.find(b=>b.id===item.artboard_id)?.name:item.type+' layer'}</small></span></button>{item.mask_id&&<button className={'ps-mask-thumb '+(item.mask_enabled===false?'disabled':'')} aria-label={'Edit mask for '+item.name} onClick={()=>{choose(item.id);setPanel('Masks');}}><img src={assetURL(item.mask_id)} alt="Layer mask"/></button>}<button className="ps-lock" aria-label={(item.locked?'Unlock ':'Lock ')+item.name} onClick={()=>edit('Toggle lock',d=>{const l=d.layers.find(l=>l.id===item.id)!;l.locked=!l.locked;})}>{item.locked?<Lock size={12}/>:<Unlock size={12}/>}</button></div>)}</div><div className="ps-layer-actions"><button aria-label="Move layer up" title="Move layer up" disabled={!current} onClick={()=>reorder(1)}><ArrowUp size={15}/></button><button aria-label="Move layer down" title="Move layer down" disabled={!current} onClick={()=>reorder(-1)}><ArrowDown size={15}/></button><button aria-label="Add layer mask" title="Add layer mask" disabled={busy||current?.type!=='image'||current.locked} onClick={()=>safe(addMask)}><Scan size={15}/></button><button aria-label="Duplicate layer" title="Duplicate layer" disabled={!current} onClick={duplicate}><Copy size={15}/></button><button aria-label="Delete layer" title="Delete layer" disabled={!current||current.locked} onClick={remove}><Trash2 size={15}/></button></div></section>
 <EditorPanels {...{doc,current,board,panel,setPanel,patch,tool,setTool,feather,setFeather,busy,bgReady,bgVariant,setBgVariant,prompt,setPrompt,model,setModel,strength,setStrength,pending,selection,assets,models,references,setReferences,variationCount,setVariationCount,variations:variationView,capabilities,past,future,label,undo,redo,boardId,updateBoard,addBoard,edit,fit}} setBoardId={activateBoard} onError={onError} onImport={()=>fileInput.current?.click()} onBackground={runBackground} onGenerate={operation=>{if(!busy)safe(()=>aiSubmission.run(()=>generate(operation)));}} onRemoveObject={()=>{if(!busy)safe(()=>aiSubmission.run(()=>generate('inpaint',true)));}} onReferenceBusy={setReferenceBusy} onChooseVariation={chooseVariation} onRemoveVariation={removeVariation} onCloseVariations={()=>setVariations(null)} onCancelVariations={()=>safe(cancelVariations)} onAddMask={()=>safe(addMask)} onRefine={operation=>safe(()=>refine(operation))} onApplyMask={()=>safe(applyMask)} onSelectionMask={reveal=>safe(()=>selectionMask(reveal))} onExportBoard={()=>safe(()=>exportImage(true))} onCancel={()=>safe(async()=>{if(pending)await api('/jobs/'+pending.job.id+'/cancel',json('POST'));})}/></aside>
  </div>
  <input ref={fileInput} hidden type="file" accept="image/png,image/jpeg,image/webp,image/tiff" onChange={e=>{const f=e.target.files?.[0];if(f)safe(()=>importFile(f));e.target.value='';}}/>
 </div>;
}
