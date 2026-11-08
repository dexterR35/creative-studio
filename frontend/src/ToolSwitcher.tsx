import { useState } from 'react';
import { ArrowLeft, ChevronRight, Film, Image, Layers, Maximize2, Palette, WandSparkles } from 'lucide-react';
import { studioWorkspaces, WorkspaceId } from './studio-catalog';

export type StudioTool = WorkspaceId | 'generate' | 'upscale' | 'edit' | 'video' | 'styles' | 'library';
const tools = [
  { id: 'generate', title: 'Image Generator', description: 'Create images from text prompts', icon: WandSparkles },
  { id: 'edit', title: 'Image Editor', description: 'Edit and compose your images', icon: Layers },
  { id: 'upscale', title: 'Image Upscaler', description: 'Enhance resolution and detail', icon: Maximize2 },
  { id: 'video', title: 'Video Generator', description: 'Turn a scene into motion', icon: Film },
  { id: 'styles', title: 'Style & Character', description: 'Save reusable creative directions', icon: Palette },
  { id: 'library', title: 'Asset Library', description: 'Find your images and original files', icon: Image },
  ...studioWorkspaces.map(({id,page,description,icon})=>({id,title:page,description,icon})),
] as const;

export function ToolSwitcher({ tool, onChange }: { tool: StudioTool; onChange: (tool: StudioTool) => void }) {
  const [open, setOpen] = useState(false);
  const current = tools.find(item => item.id === tool)!;
  return <div className={'tool-switcher' + (open ? ' is-open' : '')}>
    <div className="tool-tabs" aria-label="Media tools">
      <button type="button" className={tool !== 'video' ? 'selected' : ''} onClick={() => { setOpen(false); onChange('generate'); }}>Image</button>
      <button type="button" className={tool === 'video' ? 'selected' : ''} onClick={() => { setOpen(false); onChange('video'); }}>Video</button>
      <button type="button" className={open ? 'selected' : ''} aria-expanded={open} onClick={() => setOpen(!open)}>All tools <ChevronRight size={13}/></button>
    </div>
    {open ? <div className="tool-catalog" aria-label="Studio tools">
      <div className="catalog-heading">Your creative tools</div>
      {tools.map(({ id, title, description, icon: Icon }) => <button type="button" key={id} className={id === tool ? 'selected' : ''} onClick={() => { setOpen(false); onChange(id); }}><span className="catalog-icon"><Icon size={19}/></span><span><strong>{title}</strong><small>{description}</small></span><ChevronRight size={14}/></button>)}
    </div> : <button type="button" className={'tool-title tool-switch-button ' + (tool === 'video' ? 'video-tool' : '')} aria-label="Choose a tool" aria-expanded={false} onClick={() => setOpen(true)}><div><small><ArrowLeft size={12}/> Tools</small><h2>{current.title}</h2></div><span className="current-tool-icon"><current.icon size={20}/></span></button>}
  </div>;
}
