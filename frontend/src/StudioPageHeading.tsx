import type { ReactNode } from 'react';
import type { LucideIcon } from 'lucide-react';

export function StudioPageHeading({icon:Icon,title,description,actions}:{icon:LucideIcon;title:string;description:string;actions?:ReactNode}){
 return <div className="studio-workspace-heading"><div className="studio-workspace-title"><span className="workspace-heading-icon"><Icon size={22}/></span><div><h1>{title}</h1><p>{description}</p></div></div>{actions}</div>;
}
