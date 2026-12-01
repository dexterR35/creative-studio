import { localControls } from './access';
import { useEffect, useRef, useState } from 'react';
import { ArrowRight, ArrowUpRight, Cpu, FolderOpen, Grid2X2, Image, Images, Layers, Maximize2, Palette, Plus, Search, Video, WandSparkles, X } from 'lucide-react';
import { Asset, StudioDocument } from './api';
import type { Page } from './main';
import { thumb } from './lazy';
import { standaloneWorkspaces } from './studio-catalog';
import { Camera, Clapperboard, Layers3 } from 'lucide-react';

const tools: { page: Page; title: string; description: string; icon: typeof Image; color: string }[] = [
  { page: 'Image Generator', title: 'Image', description: 'Create images from your ideas', icon: Image, color: 'indigo' },
  { page: 'Video Generator', title: 'Video', description: 'Create a scene with motion and sound', icon: Video, color: 'green' },
  { page: 'Image Upscaler', title: 'Upscale', description: 'Enlarge and restore image details', icon: Maximize2, color: 'cyan' },
  { page: 'Image Editor', title: 'Editor', description: 'Compose with layers, masks and AI fill', icon: Layers, color: 'rose' },
  { page: 'Style & Character', title: 'Styles', description: 'Keep your favorite creative directions', icon: Palette, color: 'purple' },
  { page: 'Asset Library', title: 'Library', description: 'Browse your images and original files', icon: Images, color: 'amber' },
  { page: 'Model Manager', title: 'Models', description: 'Manage the models installed in Studio', icon: Cpu, color: 'neutral' },
  {page:'Camera Angles',title:'Camera angles',description:'Reframe an image from 96 camera viewpoints',icon:Camera,color:'neutral'},
  {page:'Motion Studio',title:'Motion Studio',description:'Swap characters, transfer motion and animate a dance',icon:Clapperboard,color:'neutral'},
  {page:'Scene Studio',title:'Scene Studio',description:'Extract and place objects, repair backgrounds and generate',icon:Layers3,color:'neutral'},
  ...standaloneWorkspaces.map(({page,description,icon})=>({page,title:page,description,icon,color:'neutral'})),
];

type Props = { docs: StudioDocument[]; assets: Asset[]; go: (page: Page) => void; onNew: () => void; openDoc: (doc: StudioDocument) => void; openAsset: (asset: Asset) => void; importProject: (file?: File) => void; onPrompt: (prompt: string) => void };

export function HomePage({ docs, assets, go, onNew, openDoc, openAsset, importProject, onPrompt }: Props) {
  const [query, setQuery] = useState('');
  const [allTools, setAllTools] = useState(false);
  const [preview, setPreview] = useState<Asset | null>(null);
  const search = useRef<HTMLInputElement>(null);
  const hour = Number(new Intl.DateTimeFormat('en-GB', { hour: 'numeric', hour12: false, timeZone: 'Europe/Bucharest' }).format(new Date()));
  const greeting = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';
  const term = query.trim().toLowerCase();
  const projects = docs.filter(doc => !term || doc.name.toLowerCase().includes(term));
  const creations = assets.filter(asset => !term || asset.name.toLowerCase().includes(term));
  const matches = tools.filter(tool => `${tool.title} ${tool.description}`.toLowerCase().includes(term));
  useEffect(() => {
    const shortcut = (event: KeyboardEvent) => { if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') { event.preventDefault(); search.current?.focus(); } };
    window.addEventListener('keydown', shortcut);
    return () => window.removeEventListener('keydown', shortcut);
  }, []);
  useEffect(() => {
    if (!preview) return;
    const close = (event: KeyboardEvent) => { if (event.key === 'Escape') setPreview(null); };
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, [preview]);
  return <div className="studio-home">
    <section className="home-welcome"><h1>{greeting}, start creating!</h1><div className="home-search"><Search size={18}/><input ref={search} aria-label="Search your work" placeholder="Search projects, creations and tools…" value={query} onChange={event => setQuery(event.target.value)}/>{query ? <button type="button" aria-label="Clear search" onClick={() => setQuery('')}><X size={16}/></button> : <kbd>Ctrl K</kbd>}</div></section>
    <div className="home-shortcuts">{[...tools.slice(0,4),...tools.filter(tool=>tool.page==='Motion Studio'||tool.page==='Scene Studio')].map(({ page, title, icon: Icon, color }) => <button key={page} onClick={() => go(page)}><span className={'home-tool-icon ' + color}><Icon size={21}/></span><strong>{title}</strong></button>)}<button onClick={() => setAllTools(!allTools)} aria-expanded={allTools}><span className="home-tool-icon neutral"><Grid2X2 size={21}/></span><strong>All tools</strong></button></div>
    {allTools && <section className="home-tool-directory"><div className="home-section-heading"><h2>Your creative tools</h2><button aria-label="Close tool directory" onClick={() => setAllTools(false)}><X size={16}/></button></div><div>{tools.map(({ page, title, description, icon: Icon }) => <button key={page} onClick={() => go(page)}><Icon size={18}/><span><strong>{title}</strong><small>{description}</small></span><ArrowUpRight size={14}/></button>)}</div></section>}
    {term ? <section className="home-search-results"><div className="home-section-heading"><h2>Search results</h2><span>{projects.length + creations.length + matches.length} matches</span></div>
      {matches.length > 0 && <div className="home-search-tools">{matches.map(tool => <button key={tool.page} onClick={() => go(tool.page)}><tool.icon size={16}/>{tool.title}<ArrowRight size={14}/></button>)}</div>}
      {projects.map(doc => <button className="home-project-link" key={doc.id} onClick={() => openDoc(doc)}><FolderOpen size={16}/><span>{doc.name || 'Untitled project'}</span><ArrowRight size={14}/></button>)}
      <div className="home-creation-grid">{creations.slice(0, 12).map(asset => <button key={asset.id} aria-label={'Preview '+asset.name} onClick={() => setPreview(asset)}><img src={thumb(asset.url)} alt={asset.name}/><span>{asset.name}</span></button>)}</div>
      {!projects.length && !creations.length && !matches.length && <p className="home-no-results">No saved work matches this search.</p>}
      <button className="home-use-prompt" onClick={() => onPrompt(query.trim())}><WandSparkles size={16}/> Use this as an image prompt <ArrowRight size={14}/></button>
    </section> : <>
      <div className="home-local-banner"><span><span className="dot"/> {localControls?'Your creative workspace, on your computer.':'Your creative workspace.'}</span><div><label><FolderOpen size={14}/> Open project<input type="file" hidden accept=".aics" onChange={event => importProject(event.target.files?.[0])}/></label><button onClick={onNew}><Plus size={14}/> New project</button></div></div>
      <div className="home-work-grid"><section className="home-projects"><div className="home-section-heading"><h2>Projects</h2><button aria-label="New project" onClick={onNew}><Plus size={15}/></button></div><div className="home-project-list">{docs.slice(0, 7).map((doc, index) => <button className="home-project-link" key={doc.id} onClick={() => openDoc(doc)}><i style={{ background: ['#d2ae4c', '#9b518c', '#9dad67', 'var(--color-accent)'][index % 4] }}/><span>{doc.name || 'Untitled project'}</span><ArrowRight size={12}/></button>)}{!docs.length && <p>Start with a blank canvas or open an existing project.</p>}</div><button className="home-project-footer" onClick={() => go('Campaign Studio')}>Organize into campaigns <ArrowRight size={13}/></button></section>
        <section className="home-recent"><div className="home-section-heading"><h2>Recent creations</h2><button onClick={() => go('Asset Library')}>View library <ArrowRight size={13}/></button></div><div className="home-creation-grid">{assets.slice(0, 8).map(asset => <button key={asset.id} aria-label={'Preview '+asset.name} onClick={() => setPreview(asset)}><img src={thumb(asset.url)} alt={asset.name} loading="lazy" decoding="async"/><span>{asset.name}</span><small>{asset.width} × {asset.height}</small></button>)}</div>{!assets.length && <div className="home-empty-work"><Image size={28}/><p>Your creations will appear here.</p><button onClick={() => go('Image Generator')}>Create your first image <ArrowRight size={14}/></button></div>}</section>
      </div>
      <section className="home-inspiration"><div className="home-section-heading"><h2>Start something new</h2><span>{localControls?'Made with your local models':'Made with Studio models'}</span></div><div className="home-feature-grid">{[{page:'Image Generator' as Page,title:'From an idea to an image',button:'Create an image',icon:Image},{page:'Video Generator' as Page,title:'Give your story some motion',button:'Create a video',icon:Video},{page:'Image Upscaler' as Page,title:'Bring the details closer',button:'Upscale an image',icon:Maximize2}].map((item,index) => <button key={item.page} className="home-feature" onClick={() => go(item.page)}>{assets[index] && <img src={thumb(assets[index].url)} alt="" loading="lazy"/>}<span className="home-feature-shade"/><span className="home-feature-content"><item.icon size={20}/><strong>{item.title}</strong><span>{item.button}<ArrowUpRight size={14}/></span></span></button>)}</div></section>
    </>}
    {preview && <div className="result-viewer" onClick={() => setPreview(null)}><section role="dialog" aria-modal="true" aria-label="Creation preview" onClick={event => event.stopPropagation()}><header><strong>{preview.name}</strong><button aria-label="Close creation preview" onClick={() => setPreview(null)} autoFocus><X size={20}/></button></header><div className="viewer-media"><img src={preview.url} alt={preview.name}/></div><footer><button onClick={() => { openAsset(preview); setPreview(null); }}><Layers size={15}/> Open in editor</button><small>{preview.width} × {preview.height}</small></footer></section></div>}
  </div>;
}
