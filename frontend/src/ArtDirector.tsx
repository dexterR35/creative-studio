import { useState, type ReactNode } from 'react';
import { ArrowRight, Camera, Check, Clapperboard, Download, Image, Plus, Save, Trash2 } from 'lucide-react';
import { download, uid } from './api';
import { GenerationLayout, GenerationResultsHeading } from './GenerationLayout';
import type { StudioTool } from './ToolSwitcher';

// Original descriptive presets: no external service or model is used to assemble a shot brief.
const fields={
 framing:{label:'Framing',options:[['wide','Wide shot','A wide establishing shot with a clear sense of place'],['medium','Medium shot','A medium shot balancing the subject and surroundings'],['close','Close-up','A close-up focused on expression and fine detail'],['macro','Macro detail','An extreme close-up of texture and small surface details'],['overhead','Overhead','A top-down composition with deliberate graphic shapes']]},
 lens:{label:'Lens',options:[['24','24 mm · Wide','24 mm wide-angle perspective with strong spatial depth'],['35','35 mm · Natural','35 mm lens perspective with natural spatial relationships'],['50','50 mm · Standard','50 mm lens perspective with balanced proportions'],['85','85 mm · Portrait','85 mm portrait perspective with compressed depth and a soft background'],['anamorphic','Anamorphic','Anamorphic cinematic framing, oval bokeh and restrained horizontal flares']]},
 motion:{label:'Camera movement',options:[['locked','Locked off','The camera remains locked off and stable'],['dolly','Slow dolly in','The camera slowly dollies toward the subject'],['pull','Slow pull back','The camera slowly pulls back to reveal the surroundings'],['orbit','Gentle orbit','The camera makes a gentle arc around the subject'],['track','Tracking shot','The camera tracks alongside the moving subject'],['pan','Slow pan','The camera pans slowly across the scene']]},
 lighting:{label:'Lighting',options:[['soft','Soft daylight','Soft diffused daylight, gentle contrast and natural skin tones'],['golden','Golden hour','Warm low-angle sunlight, long shadows and soft rim light'],['noir','Low-key noir','Low-key directional lighting, deep shadows and sculpted highlights'],['studio','Studio softbox','Large soft studio lighting with controlled reflections and clean separation'],['neon','Neon night','Colored practical lights, soft neon reflections and a dark night atmosphere']]},
 palette:{label:'Color direction',options:[['natural','Natural','A natural, restrained color palette'],['warm','Warm film','Warm highlights, muted greens and subtle film grain'],['cool','Cool & quiet','Cool blue-gray tones with soft highlights and restrained saturation'],['contrast','Rich contrast','Deep blacks, rich color separation and controlled highlight roll-off'],['mono','Monochrome','Black-and-white tonal separation with detailed midtones']]},
 tempo:{label:'Tempo',options:[['slow','Slow & deliberate','Slow, deliberate subject movement'],['natural','Natural','Natural, unhurried subject movement'],['dynamic','Dynamic','Energetic subject movement with a clear visual focus']]}
} as const;
type Field=keyof typeof fields;
type Shot={id:string;scene:string;framing:string;lens:string;motion:string;lighting:string;palette:string;tempo:string};
const keys=Object.keys(fields) as Field[];
const newShot=():Shot=>({id:uid(),scene:'',framing:'wide',lens:'35',motion:'dolly',lighting:'soft',palette:'natural',tempo:'slow'});
function loadShots():Shot[]{
 try{const saved=JSON.parse(localStorage.getItem('creative-studio.shot-plan')||'null');if(Array.isArray(saved)&&saved.length)return saved.slice(0,12).filter(shot=>shot&&typeof shot.scene==='string').map(shot=>{const next={...newShot(),scene:shot.scene.slice(0,2500)};for(const key of keys)if(fields[key].options.some(option=>option[0]===shot[key]))next[key]=shot[key];return next;});}catch{}
 return [newShot()];
}
export function composeShot(shot:Shot,video=true){
 const descriptions=keys.filter(key=>video||!['motion','tempo'].includes(key)).map(key=>fields[key].options.find(option=>option[0]===shot[key])?.[2]).filter(Boolean);
 return [shot.scene.trim(),...descriptions].filter(Boolean).join('. ')+'.';
}
export function ArtDirector({onUseVideo,onUseImage,onError,onToolChange,children}:{onUseVideo:(prompt:string)=>void;onUseImage:(prompt:string)=>void;onError:(message:string)=>void;onToolChange:(tool:StudioTool)=>void;children?:ReactNode}){
 const [shots,setShots]=useState<Shot[]>(()=>{const loaded=loadShots();return loaded.length?loaded:[newShot()];});
 const [index,setIndex]=useState(0);const [saved,setSaved]=useState(false);
 const shot=shots[Math.min(index,shots.length-1)];const prompt=composeShot(shot);const ready=!!shot.scene.trim();
 const update=(value:Partial<Shot>)=>{setSaved(false);setShots(current=>current.map(item=>item.id===shot.id?{...item,...value}:item));};
 const save=()=>{try{localStorage.setItem('creative-studio.shot-plan',JSON.stringify(shots));setSaved(true);}catch{onError('This browser could not save the shot plan.');}};
 return <GenerationLayout tool="cinema" onToolChange={onToolChange} controls={<>
  <div className="director-shot-tabs" aria-label="Shot list">{shots.map((item,i)=><button type="button" key={item.id} aria-pressed={i===index} className={i===index?'selected':''} onClick={()=>setIndex(i)}><Clapperboard size={13}/> Shot {String(i+1).padStart(2,'0')}</button>)}<button type="button" disabled={shots.length>=12} onClick={()=>{setShots(current=>[...current,newShot()]);setIndex(shots.length);setSaved(false);}}><Plus size={13}/> Add shot</button></div>
  <div className="director-controls"><div className="studio-section-head"><h3>Shot {String(index+1).padStart(2,'0')}</h3>{shots.length>1&&<button type="button" aria-label="Remove current shot" onClick={()=>{setShots(current=>current.filter(item=>item.id!==shot.id));setIndex(Math.max(0,index-1));setSaved(false);}}><Trash2 size={13}/></button>}</div><label>Scene<textarea aria-label="Director scene" maxLength={2500} rows={4} value={shot.scene} placeholder="A ceramic sculpture on a stone pedestal, morning light entering a quiet gallery…" onChange={event=>update({scene:event.target.value})}/></label><div className="director-fields">{keys.map(key=><label key={key}>{fields[key].label}<select aria-label={'Director '+fields[key].label.toLowerCase()} value={shot[key]} onChange={event=>update({[key]:event.target.value})}>{fields[key].options.map(([id,label])=><option key={id} value={id}>{label}</option>)}</select></label>)}</div><div className="director-save-actions"><button type="button" onClick={save}>{saved?<Check size={14}/>:<Save size={14}/>} {saved?'Shot plan saved':'Save shot plan'}</button><button type="button" onClick={()=>download(new Blob([JSON.stringify({version:1,shots:shots.map((item,i)=>({number:i+1,...item,prompt:composeShot(item)}))},null,2)],{type:'application/json'}),'studio-shot-plan.json')}><Download size={14}/> Export JSON</button></div><small role="status">{saved?'Saved in this browser.':'Plan up to 12 shots. Save to keep your plan in this browser.'}</small></div>
  <div className="generate-submit director-apply">
   <button type="button" className="primary full" disabled={!ready} onClick={()=>onUseVideo(prompt)}><Clapperboard size={14}/> Use in video <ArrowRight size={14}/></button>
   <button type="button" disabled={!ready} onClick={()=>onUseImage(composeShot(shot,false))}><Image size={14}/> Use for still</button>
  </div>
 </>}>
 <GenerationResultsHeading title="Shot preview"/>
  <div className="director-preview"><div className="director-viewfinder"><span className="viewfinder-corner a"/><span className="viewfinder-corner b"/><span className="viewfinder-corner c"/><span className="viewfinder-corner d"/><div><Camera size={34} strokeWidth={1}/><span>SHOT {String(index+1).padStart(2,'0')} · CREATIVE BRIEF</span><h3>{fields.framing.options.find(option=>option[0]===shot.framing)?.[1]}</h3><p>{fields.lens.options.find(option=>option[0]===shot.lens)?.[1]} <span>·</span> {fields.lighting.options.find(option=>option[0]===shot.lighting)?.[1]}</p></div><small>Composition guide · No image rendered</small></div><div className="director-prompt"><div className="studio-section-head"><h3>Composed prompt</h3><span>Shot {index+1}</span></div><p className={ready?'':'muted'}>{ready?prompt:'Describe your scene to complete this shot brief. Camera, lighting and color directions will be added automatically.'}</p><small>Transfers this shot’s prompt. Generation starts only when you press Generate. Camera directions are prompt guidance; results depend on the selected model.</small></div></div>
 {children}
 </GenerationLayout>;
}
