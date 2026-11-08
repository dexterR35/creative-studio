import { ReactNode } from 'react';
import { Activity, ArrowRight, ArrowUpRight, Cpu, FolderOpen, Image, Images, Layers, Maximize2, Plus, Sparkles, Video, WandSparkles } from 'lucide-react';
import { Asset, GPU, Model, StudioDocument } from './api';
import { hiddenModels, modelTagline } from './image-models';
import { ModelIcon, modelState } from './ModelPicker';
import type { Page } from './main';
import { thumb as preview } from './lazy';

const tools: { page: Page; title: string; text: string; icon: typeof Image; tag?: string }[] = [
  { page: 'Image Generator', title: 'Image Generator', text: 'Turn a prompt into an image', icon: WandSparkles, tag: 'Qwen · FLUX' },
  { page: 'Image Upscaler', title: 'Image Upscaler', text: 'Enlarge and restore detail', icon: Maximize2, tag: 'SeedVR2' },
  { page: 'Video Generator', title: 'Video Generator', text: 'Scenes with sound', icon: Video, tag: 'H3' },
  { page: 'Image Editor', title: 'Image Editor', text: 'Layers, masks and fill', icon: Layers },
  { page: 'Asset Library', title: 'Assets', text: 'Everything you made', icon: Images },
  { page: 'Model Manager', title: 'Models', text: 'Downloads and status', icon: Cpu },
];

type Props = { docs: StudioDocument[]; assets: Asset[]; models: Model[]; results: number; active: number; gpu: GPU | null; newButton: ReactNode; go: (p: Page) => void; onNew: () => void; openDoc: (d: StudioDocument) => void; importProject: (f?: File) => void; assetCard: (a: Asset) => ReactNode };

export function Dashboard({ docs, assets, models, results, active, gpu, newButton, go, onNew, openDoc, importProject, assetCard }: Props) {
  const thumb = (doc: StudioDocument) => doc.layers.find(l => l.asset_id)?.asset_id;
  const ready = models.filter(m => !hiddenModels.has(m.id));
  return <div className="dashboard">
    <div className="page-heading"><div><div className="eyebrow">YOUR CREATIVE WORKSPACE</div><h1>Make something extraordinary.</h1><p>From the first idea to the final campaign. All on your machine.</p></div>{newButton}</div>

    <div className="hero compact-hero">
      <div className="hero-copy"><span className="pill"><Sparkles size={12}/> IMAGINATION, IN PRODUCTION</span><h2>Your vision. <em>Without limits.</em></h2><p>Generate distinctive visuals, build with layers, and turn ideas into your next creative.</p><button className="primary" onClick={() => go('Image Generator')}><WandSparkles size={15}/> Start creating <ArrowRight size={15}/></button></div>
      <div className="hero-art" aria-hidden="true"><div className="orbit orbit-one"/><div className="orbit orbit-two"/><div className="orb"/><div className="star star-one">✦</div><div className="star star-two">✦</div></div>
    </div>

    <div className="tool-cards">{tools.map(({ page, title, text, icon: Icon, tag }) =>
      <button key={page} className="tool-card" onClick={() => go(page)}>
        <span className="tool-card-icon"><Icon size={17}/></span>
        <span className="tool-card-text"><strong>{title}</strong><small>{text}</small></span>
        {tag && <em>{tag}</em>}
        <ArrowUpRight className="tool-card-go" size={14}/>
      </button>)}
    </div>

    <div className="mini-stats">
      <div><small><Images size={13}/> Generated</small><strong>{results}<span>visuals</span></strong></div>
      <div><small><Layers size={13}/> Projects</small><strong>{docs.length}<span>editable</span></strong></div>
      <div><small><Activity size={13}/> Active jobs</small><strong>{active}<span>{active ? 'in queue' : 'ready'}</span></strong></div>
      <div className="wide"><small><Cpu size={13}/> {gpu?.name.replace('NVIDIA GeForce ', '') || 'GPU memory'}</small><strong>{gpu ? (gpu.used_mb / 1024).toFixed(1) : '—'}<span>/ {gpu ? (gpu.total_mb / 1024).toFixed(0) : '—'} GB</span></strong><div className="meter"><span style={{ width: `${gpu ? gpu.used_mb / gpu.total_mb * 100 : 0}%` }}/></div></div>
    </div>

    <div className="section-title"><h2>Models <span>{ready.length}</span></h2><button className="text-button" onClick={() => go('Model Manager')}>Manage <ArrowRight size={14}/></button></div>
    <div className="model-strip">{ready.map(m => { const state = modelState(m); return <button key={m.id} className="model-mini" onClick={() => go(m.task === 'upscale' ? 'Image Upscaler' : m.task === 'video' ? 'Video Generator' : 'Image Generator')}>
      <span className="catalog-icon"><ModelIcon task={m.task} size={14}/></span><span><strong>{m.name}</strong><small>{modelTagline(m.id)}</small></span><i className={'state-dot ' + state} title={state}/>
    </button>; })}</div>

    <div className="section-title"><h2>Recent projects <span>{docs.length}</span></h2><label className="text-button">Open .aics <FolderOpen size={14}/><input hidden type="file" accept=".aics" onChange={e => importProject(e.target.files?.[0])}/></label></div>
    <div className="projects-grid">
      <button className="new-project-card" onClick={onNew}><span><Plus size={20}/></span><strong>New project</strong><small>Blank canvas</small></button>
      {docs.slice(0, 7).map(doc => <button className="project-card" key={doc.id} onClick={() => openDoc(doc)}>
        <div className="project-thumbnail">{thumb(doc) ? <img src={preview(`/api/v1/assets/${thumb(doc)}/file`)} alt="" loading="lazy" decoding="async"/> : <Layers size={26}/>}<span>{doc.width} × {doc.height}</span></div>
        <div className="project-meta"><strong>{doc.name || 'Untitled'}</strong><small>{doc.layers.length} layer{doc.layers.length === 1 ? '' : 's'}</small></div>
      </button>)}
    </div>

    <div className="section-title"><h2>Latest assets <span>{assets.length}</span></h2><button className="text-button" onClick={() => go('Asset Library')}>View library <ArrowRight size={14}/></button></div>
    {assets.length ? <div className="asset-grid">{assets.slice(0, 6).map(assetCard)}</div> : <div className="empty-inline"><Image size={22}/><div><strong>A fresh canvas for your ideas</strong><p>Your generated and imported visuals will appear here.</p></div><button onClick={() => go('Image Generator')}>Generate your first image <ArrowRight size={14}/></button></div>}
  </div>;
}
