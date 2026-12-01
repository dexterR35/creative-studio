import { useEffect, useState } from 'react';
import { ChevronDown, Film, Music2 } from 'lucide-react';
import { FeatureGroup, StudioFeature, toolFeatures } from './studio-features';
import { catalogMatches } from './catalog-search';

export function FeatureNavigation({selected,onSelect}:{selected:StudioFeature|null;onSelect:(feature:StudioFeature)=>void}){
 const [expanded,setExpanded]=useState<Exclude<FeatureGroup,'Image'>[]>([]);
 const [query,setQuery]=useState('');
 const current=selected;
 useEffect(()=>{if(selected&&selected.group!=='Image')setExpanded([selected.group]);},[selected]);
 return <div className="feature-navigation">{(['Video','Audio'] as const).map(group=>{const Icon=group==='Video'?Film:Music2;const open=expanded.includes(group);return <div key={group}><button type="button" className={'nav-item feature-nav-toggle'+(current?.group===group?' has-selection':'')} aria-label={group+' apps'} title={group+' apps'} aria-expanded={open} onClick={()=>{setQuery('');setExpanded(open?[]:[group]);}}><Icon size={16}/><span>{group} apps</span><small className="feature-group-count">{toolFeatures.filter(feature=>feature.group===group).length}</small><ChevronDown size={12} className={open?'expanded':''}/></button>{open&&<div className="feature-nav-items"><input className="feature-nav-search" aria-label={'Search '+group+' apps'} placeholder="Search tools…" value={query} onChange={event=>setQuery(event.target.value)}/>{toolFeatures.filter(feature=>feature.group===group&&(feature.id===current?.id||catalogMatches(`${feature.id} ${feature.aliases?.join(' ')||''} ${feature.name} ${feature.description}`,query))).map(feature=><button type="button" key={feature.id} className={current?.id===feature.id?'selected':''} title={feature.name+(feature.mode==='planned'?' · Adapter planned':feature.mode==='workbench'?' · Connected workspace':' · Existing tool handoff')} aria-label={feature.name} aria-current={current?.id===feature.id?'page':undefined} onClick={()=>onSelect(feature)}><i className={feature.mode==='planned'?'planned':''}/><span>{feature.name}</span></button>)}</div>}</div>;})}</div>;
}
