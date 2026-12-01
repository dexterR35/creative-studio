import { ArrowUpRight, LoaderCircle, X } from 'lucide-react';
import { Job } from './api';
import { imageModelLabel } from './image-models';

export const isActive = (job?: Job | null) => !!job && ['queued','running','cancelling'].includes(job.status);

export type GenerationActivity = {title:string;stage:string;progress:number|null;canCancel:boolean};

function progressDisplay(value:number|null) {
  return value===null ? undefined : Math.max(0,Math.min(100,Math.round(value)));
}

export function GenerationMotion({job, compact=false, onCancel}: {job:Job;compact?:boolean;onCancel?:()=>void}) {
  const title=job.status==='queued'?'Waiting in queue':job.status==='cancelling'?'Stopping generation':job.type==='upscale'?'Enhancing your image':job.type==='video'?'Creating your video':job.type==='editing'?'Editing your image':'Creating your image';
  return <GenerationGraphic activity={{title,stage:job.stage,progress:job.progress,canCancel:job.status!=='cancelling'}} model={imageModelLabel(job.payload.model||'Local processing')} compact={compact} onCancel={onCancel}/>;
}

export function GenerationGraphic({activity, model, compact=false, onCancel}: {activity:GenerationActivity;model?:string;compact?:boolean;onCancel?:()=>void}) {
  const progress=progressDisplay(activity.progress);
  return <div className={'generation-motion '+(compact?'compact':'')} role="status" aria-label={activity.stage}>
    {onCancel&&<button type="button" className="motion-cancel" disabled={!activity.canCancel} onClick={onCancel}><X size={13} aria-hidden="true"/> Cancel</button>}
    <div className="motion-particles" aria-hidden="true">{Array.from({length:18},(_,index)=><i key={index} style={{left:`${(index*47)%96+2}%`,top:`${(index*29)%78+11}%`,animationDelay:`${index*-.35}s`}}/>)}</div>
    <div className="motion-caption">
      <h2>{activity.title}</h2>
      <p>{activity.stage}</p>
      {progress!==undefined&&<div className="motion-percent">{progress}%</div>}
      <div className="motion-track" role="progressbar" aria-label="Generation progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress}><i className={progress===undefined?'indeterminate':undefined} style={progress===undefined?undefined:{width:progress+'%'}}/></div>
      {model&&<div className="motion-meta">{model}</div>}
    </div>
  </div>;
}

export function jobActivity(job:Job):GenerationActivity {
  const title=job.status==='queued'?'Waiting in queue':job.status==='cancelling'?'Stopping generation':job.type==='upscale'?'Enhancing image':job.type==='video'?'Generating video':job.type==='background'?'Removing background':job.type==='editing'?'Editing image':job.type==='install'?'Downloading model':job.type==='unload'?'Freeing GPU memory':'Creating your image';
  return {title,stage:job.stage,progress:job.progress,canCancel:job.status!=='cancelling'};
}

export function ActivityBar({activity,count=1,onOpen,onCancel}: {activity:GenerationActivity;count?:number;onOpen:()=>void;onCancel:()=>void}) {
  const progress=progressDisplay(activity.progress);
  return <div className="studio-activity"><span className="activity-signal" aria-hidden="true"><LoaderCircle size={15} className="spin"/></span><button type="button" className="activity-copy" onClick={onOpen} title={activity.stage}><strong>{activity.title}</strong><span>{activity.stage}</span></button>{count>1&&<span className="activity-queue" title={`${count-1} more jobs in queue`}>{count-1} queued</span>}<span className="activity-percent">{progress===undefined?'':`${progress}%`}</span><div className="activity-controls"><button type="button" title="Open processing workspace" aria-label="Open processing workspace" onClick={onOpen}><ArrowUpRight size={15}/></button><button type="button" title="Cancel active job" aria-label="Cancel active job" disabled={!activity.canCancel} onClick={onCancel}><X size={15}/></button></div><div className="activity-meter" role="progressbar" aria-label="Overall generation progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress}><i className={progress===undefined?'indeterminate':undefined} style={progress===undefined?undefined:{width:progress+'%'}}/></div></div>;
}
