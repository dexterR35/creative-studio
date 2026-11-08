import type { ReactNode } from 'react';
import { ArrowRight, Check, Download, LockKeyhole, Save, type LucideIcon } from 'lucide-react';
import type { Model } from './api';
import { fitLabel, type PlannedModel } from './studio-catalog';
import { PlannedModelCard } from './StudioPlans';

type Option=string|{value:string;label:string};
export function StudioField({label,value,onChange,options,type='text',rows=4,min,max,step,maxChoices,required,maxLength,placeholder,ariaLabel}:{label:string;value:string;onChange:(value:string)=>void;options?:Option[];type?:'text'|'number'|'color'|'textarea'|'select';rows?:number;min?:number;max?:number;step?:number;maxChoices?:number;required?:boolean;maxLength?:number;placeholder?:string;ariaLabel?:string}){
 const common={'aria-label':ariaLabel||label,value,required,onChange:(event:{target:{value:string}})=>onChange(event.target.value)};
 const choices=options?.map(option=>typeof option==='string'?{value:option,label:option}:option);const selected=value.split('|').filter(Boolean);
 if(choices&&maxChoices)return <fieldset className="studio-choice-field" aria-label={ariaLabel||label}><legend>{label}</legend><div className="studio-choice-group">{choices.map(item=><button key={item.value} type="button" aria-pressed={selected.includes(item.value)} disabled={!selected.includes(item.value)&&selected.length>=maxChoices} onClick={()=>onChange((selected.includes(item.value)?selected.filter(current=>current!==item.value):[...selected,item.value]).join('|'))}>{item.label}</button>)}<small>Choose up to {maxChoices}</small></div></fieldset>;
 return <label>{label}{choices?<select {...common}>{choices.map(item=><option key={item.value} value={item.value}>{item.label}</option>)}</select>:type==='textarea'?<textarea {...common} rows={rows} maxLength={maxLength} placeholder={placeholder}/>:<input {...common} type={type} min={min} max={max} step={step??'any'} maxLength={maxLength} placeholder={placeholder}/>}</label>;
}
export function StudioPanel({title,meta,children,className=''}:{title:string;meta?:string;children:ReactNode;className?:string}){
 return <section className={'studio-setup-panel '+className}><div className="studio-section-head"><h2>{title}</h2>{meta&&<span>{meta}</span>}</div>{children}</section>;
}
export function StudioSetupActions({saved,onSave,onExport,disabled=false,primary=false}:{saved:boolean;onSave:()=>void;onExport?:()=>void;disabled?:boolean;primary?:boolean}){
 return <div className="feature-save-actions"><button type="button" className={primary?'primary':''} disabled={disabled} onClick={onSave}>{saved?<Check size={14}/>:<Save size={14}/>} {saved?'Setup saved':'Save setup'}</button>{onExport&&<button type="button" disabled={disabled} onClick={onExport}><Download size={14}/> Export setup</button>}</div>;
}
export function StudioOutputPanel({icon:Icon,title,meta,footer,children,className=''}:{icon:LucideIcon;title:string;meta:string;footer:string;children:ReactNode;className?:string}){
 return <section className={'studio-output-panel '+className} aria-label="Output workspace"><div className="studio-output-toolbar"><span><Icon size={14}/>{title}</span><span>{meta}</span></div>{children}<div className="studio-output-footer"><LockKeyhole size={13}/>{footer}</div></section>;
}
export function ModelCompatibility({model,models,saved,onToggle,onModels,existing=false,source}:{model:PlannedModel;models:Model[];saved:boolean;onToggle:()=>void;onModels:()=>void;existing?:boolean;source?:string}){
 return <section className="model-compatibility"><div className="workspace-model-heading"><div><h2>Model & compatibility</h2><p>{fitLabel(model)} · Source memory references are not measurements on your GPU.</p></div><button type="button" onClick={onModels}>All model plans <ArrowRight size={13}/></button></div><div className="feature-model-card"><PlannedModelCard model={model} models={models} saved={saved} onToggle={onToggle}/><div className="feature-compatibility"><h3>Integration in this Studio</h3><p>{existing?'This setup transfers to an existing Studio tool. The source project’s complete graph has not been imported.':'This model or operation still needs a compatible Studio adapter and runtime validation.'}</p><p>{model.hardware}</p>{model.license?.includes('NC')&&<p className="noncommercial-note">Model license: {model.license} · Non-commercial use.</p>}<a href={source||model.source} target="_blank" rel="noreferrer">{source?'Original app definition':'Model source'} <ArrowRight size={12}/></a></div></div></section>;
}
