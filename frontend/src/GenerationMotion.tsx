import { ArrowUpRight, LoaderCircle, X } from 'lucide-react';
import { Job } from './api';
import { imageModelLabel } from './image-models';
import './GenerationMotion.css';

export const isActive = (job?: Job | null) => !!job && ['queued','running','cancelling'].includes(job.status);

export function GenerationMotion({job, compact=false, onCancel}: {job:Job;compact?:boolean;onCancel?:()=>void}) {
  const progress=Math.max(0,Math.min(100,Math.round(job.progress||0)));
  const title=job.status==='queued'?'Waiting in queue':job.status==='cancelling'?'Stopping generation':job.type==='upscale'?'Enhancing your image':job.type==='video'?'Creating your video':job.type==='editing'?'Editing your image':'Creating your image';
  return <div className={'generation-motion '+(compact?'compact':'')} role="status" aria-label={job.stage}>
    {onCancel&&<button type="button" className="motion-cancel" onClick={onCancel}><X size={13} aria-hidden="true"/> Cancel</button>}
    <div className="motion-particles" aria-hidden="true">{Array.from({length:18},(_,index)=><i key={index} style={{left:`${(index*47)%96+2}%`,top:`${(index*29)%78+11}%`,animationDelay:`${index*-.35}s`}}/>)}</div>
    <div className="motion-caption">
      <h2>{title}</h2>
      <p>{job.stage}</p>
      <div className="motion-percent" role="progressbar" aria-label="Generation progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress}>{progress}%</div>
      <div className="motion-track" aria-hidden="true"><i style={{width:progress+'%'}}/></div>
      <div className="motion-meta">{imageModelLabel(job.payload.model||'Local processing')}</div>
    </div>
  </div>;
}

export function ActivityBar({job,count,onOpen,onCancel}: {job:Job;count:number;onOpen:()=>void;onCancel:()=>void}) {
  const progress=Math.max(0,Math.min(100,Math.round(job.progress||0)));
  const title=job.status==='queued'?'Waiting in queue':job.status==='cancelling'?'Stopping generation':job.type==='upscale'?'Enhancing image':job.type==='video'?'Generating video':job.type==='background'?'Removing background':job.type==='editing'?'Editing image':job.type==='install'?'Downloading model':job.type==='unload'?'Freeing GPU memory':'Creating your image';
  return <div className="studio-activity"><span className="activity-signal" aria-hidden="true"><LoaderCircle size={15} className="spin"/></span><button type="button" className="activity-copy" onClick={onOpen} title={job.stage}><strong>{title}</strong><span>{job.stage}</span></button>{count>1&&<span className="activity-queue" title={`${count-1} more jobs in queue`}>{count-1} queued</span>}<span className="activity-percent">{progress}%</span><div className="activity-controls"><button type="button" title="Open processing workspace" aria-label="Open processing workspace" onClick={onOpen}><ArrowUpRight size={15}/></button><button type="button" title="Cancel active job" aria-label="Cancel active job" disabled={job.status==='cancelling'} onClick={onCancel}><X size={15}/></button></div><div className="activity-meter" role="progressbar" aria-label="Overall generation progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress}><i style={{width:progress+'%'}}/></div></div>;
}
