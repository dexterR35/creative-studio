import manifests from './catalog-source/freefield-apps.json';
import artifacts from './catalog-source/freefield-artifacts.json';
import type { StudioFeature, FeatureField } from './studio-features';
import type { PlannedModel } from './studio-catalog';

type SourceInput={id:string;type:string;label?:string;required?:boolean;default?:unknown;min?:number;max?:number;step?:number;multiple?:{max:number;join?:string};options?:{value:unknown;label:string}[];templates?:string[]};
type SourceApp={id:string;name:string;section:string;pack:string;summary:string;status:string;inputs:SourceInput[];modelIds:number[]};
export const sourceApps=manifests as SourceApp[];
export const sourceArtifacts=artifacts as {repo:string;file:string;gb?:number;license?:string;gated?:boolean}[];
// Native generation and editing already have a single canonical Studio entry.
export const nativeSourceApps=new Set(['smoke','smoke-invert','create-image','z-image','video','video-t2v','h3-video','h3-photo','edit','inpaint','cinema-studio']);
const packModel:Record<string,string>={'image-flux3':'flux-cinema','image-qwen-edit':'qwen-relight','video-ltx25':'ltx-t2v','video-wan-effects':'wan-effects','video-wan-camera':'wan-camera','video-h3':'h3-video','video-wan':'wan-animate2','video-scail':'scail2','image-krea2':'freefield-krea2','image-moss':'freefield-moss'};
const specialModel:Record<string,string>={'depth-map':'moge2','remove-bg':'birefnet-chain','video-remove-bg':'birefnet-chain','upscale':'seedvr-video','upscale-video':'seedvr-video','smooth':'film','music':'minimax-music3','sfx':'stable-audio3','cinema-video':'ltx-cinema'};
const nonPromptGraphs=new Set(['face-swap','expand-image','paint-app']);
const stringValue=(value:unknown)=>Array.isArray(value)?value.map(String).join('|'):typeof value==='boolean'?(value?'true':'false'):value===null||value===undefined?'':String(value);
const sourceField=(input:SourceInput):FeatureField=>{
 const options=input.options?.map(option=>({value:stringValue(option.value),label:option.label}));
 const type=input.type==='toggle'?'select':options?'select':['slider','number','seed'].includes(input.type)?'number':input.type==='textarea'?'textarea':'text';
 const choices=input.type==='toggle'?[{value:'true',label:'On'},{value:'false',label:'Off'}]:options;
 return {id:input.id,label:input.label||input.id,type,options:choices,value:input.default!==undefined?stringValue(input.default):choices?.[0]?.value||'',min:input.type==='seed'?-1:input.min,max:input.type==='seed'?Number.MAX_SAFE_INTEGER:input.max,step:input.step,maxChoices:input.multiple?.max,required:input.required};
};
export const freefieldFeatures:StudioFeature[]=sourceApps.filter(app=>!nativeSourceApps.has(app.id)).map(app=>{
 const images=app.inputs.filter(input=>input.type==='image');
 const templates=Array.from(new Set(app.inputs.flatMap(input=>input.templates||[])));
 const promptReady=app.section==='image'&&app.pack==='image-flux3'&&templates.length>0&&!nonPromptGraphs.has(app.id)&&images.length<=4;
 return {id:app.id,name:app.name,group:app.section==='video'?'Video':app.section==='audio'?'Audio':'Image',description:app.summary,model:specialModel[app.id]||packModel[app.pack]||'flux-cinema',mode:promptReady?'image':'planned',images:images.length||undefined,minImages:images.filter(input=>input.required).length||undefined,imageLabels:images.map(input=>input.label||input.id),video:app.inputs.some(input=>input.type==='video'),audio:app.inputs.some(input=>input.type==='audio'),fields:app.inputs.filter(input=>!['image','video','audio'].includes(input.type)&&input.id!=='details').map(sourceField),promptTemplates:templates,sourceApp:app.id,sourceModelIds:app.modelIds,note:promptReady?'Prompt preset using the existing image generator. Review reference order and generator settings before running; the original workflow graph is not imported.':'Original controls are available for planning. The source workflow and matching nodes still need a Studio adapter.'};
});
export const freefieldModels:PlannedModel[]=[
 {id:'freefield-krea2',name:'Krea 2 Turbo · Styles / reference',workspace:'cinema',scope:'Image',family:'Krea',description:'Style and style-reference workflows with Krea’s dedicated LoRAs.',memory:19.4,tier:'upgrade',hardware:'Freefield reports 19.4 GB for this profile. Its runtime, model access and community license still need review here.',source:'https://github.com/neuregex/freefield/tree/main/apps/styles',license:'Krea 2 Community License'},
 {id:'freefield-moss',name:'MOSS-Image SFT · Layout',workspace:'cinema',scope:'Image',family:'MOSS',description:'A source draft for layout-aware image generation.',memory:13,tier:'review',hardware:'Freefield reports 13.0 GB for its draft profile. Not installed or validated in Studio.',source:'https://github.com/neuregex/freefield/tree/main/apps/moss-image',license:'Apache-2.0'},
];
