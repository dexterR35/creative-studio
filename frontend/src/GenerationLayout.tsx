import type { ReactNode, Ref } from 'react';
import type { LucideIcon } from 'lucide-react';
import { ToolSwitcher, type StudioTool, type ToolHeading } from './ToolSwitcher';

type Props = {
  tool: StudioTool;
  toolHeading?: ToolHeading;
  onToolChange: (tool: StudioTool) => void;
  controls: ReactNode;
  children: ReactNode;
  resultsRef?: Ref<HTMLElement>;
};

export function GenerationLayout({tool,toolHeading,onToolChange,controls,children,resultsRef}:Props) {
  return <div className="generation-layout">
    <section className="generation-controls" aria-label="Generation controls">
      <ToolSwitcher tool={tool} heading={toolHeading} onChange={onToolChange}/>
      <div className="generation-fields">{controls}</div>
    </section>
    <section className="creations-workspace" aria-label="Preview and results" ref={resultsRef}>{children}</section>
  </div>;
}

export function GenerationResultsHeading({title,count,children}:{title:string;count?:number;children?:ReactNode}) {
  return <header className="creations-heading"><h1>{title}{count!==undefined&&<span>{count}</span>}</h1>{children}</header>;
}

export function GenerationEmpty({icon:Icon,title,children}:{icon:LucideIcon;title:string;children?:ReactNode}) {
  return <div className="creations-empty"><Icon size={36}/><h2>{title}</h2>{children&&<p>{children}</p>}</div>;
}

export function SourceImagePreview({url,alt,caption}:{url:string;alt:string;caption?:string}) {
  return <div className="comparison-empty"><img src={url} alt={alt}/>{caption&&<span className="ready-to-enhance">{caption}</span>}</div>;
}
