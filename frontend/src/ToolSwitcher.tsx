import { useState } from 'react';
import { ArrowLeft, Camera, ChevronRight, Clapperboard, Eraser, Film, Image, Layers, Layers3, Maximize2, Palette, WandSparkles, type LucideIcon } from 'lucide-react';
import { standaloneWorkspaces } from './studio-catalog';

const tools = [
  { id: 'generate', title: 'Image Generator', description: 'Create images from text prompts', icon: WandSparkles },
  { id: 'edit', title: 'Image Editor', description: 'Edit and compose your images', icon: Layers },
  { id: 'upscale', title: 'Image Upscaler', description: 'Enhance resolution and detail', icon: Maximize2 },
  { id: 'remove-bg', title: 'Remove background', description: 'Isolate a subject with BiRefNet', icon: Eraser },
  { id: 'video', title: 'Video Generator', description: 'Turn a scene into motion', icon: Film },
  { id: 'motion', title: 'Motion Studio', description: 'Transfer movement or replace a character', icon: Clapperboard },
  { id: 'scene', title: 'Scene Studio', description: 'Compose image layers in depth', icon: Layers3 },
  { id: 'camera', title: 'Camera Angles', description: 'Reframe an image from another viewpoint', icon: Camera },
  { id: 'styles', title: 'Style & Character', description: 'Save reusable creative directions', icon: Palette },
  { id: 'library', title: 'Asset Library', description: 'Find your images and original files', icon: Image },
  ...standaloneWorkspaces.map(({id,page,description,icon})=>({id,title:page,description,icon})),
] as const;
export type StudioTool = typeof tools[number]['id'];
export type ToolHeading = {title:string;icon:LucideIcon};

export function ToolSwitcher({tool,heading,onChange}:{tool:StudioTool;heading?:ToolHeading;onChange:(tool:StudioTool)=>void}) {
  const [open, setOpen] = useState(false);
  const current = heading || tools.find(item => item.id === tool)!;
  const video = tool === 'video' || tool === 'motion';
  return <div className={'tool-switcher' + (open ? ' is-open' : '')}>
    <div className="tool-tabs" aria-label="Media tools">
      <button type="button" className={!video ? 'selected' : ''} onClick={() => { setOpen(false); onChange('generate'); }}>Image</button>
      <button type="button" className={video ? 'selected' : ''} onClick={() => { setOpen(false); onChange('video'); }}>Video</button>
      <button type="button" className={open ? 'selected' : ''} aria-expanded={open} onClick={() => setOpen(!open)}>All tools <ChevronRight size={13}/></button>
    </div>
    {open ? <div className="tool-catalog" aria-label="Studio tools">
      <div className="catalog-heading">Your creative tools</div>
      {tools.map(({ id, title, description, icon: Icon }) => <button type="button" key={id} className={!heading && id === tool ? 'selected' : ''} onClick={() => { setOpen(false); onChange(id); }}><span className="catalog-icon"><Icon size={19}/></span><span><strong>{title}</strong><small>{description}</small></span><ChevronRight size={14}/></button>)}
    </div> : <button type="button" className="tool-title tool-switch-button" aria-label="Choose a tool" aria-expanded={false} onClick={() => setOpen(true)}><div><small><ArrowLeft size={12}/> Tools</small><h2>{current.title}</h2></div><span className="current-tool-icon"><current.icon size={20}/></span></button>}
  </div>;
}
