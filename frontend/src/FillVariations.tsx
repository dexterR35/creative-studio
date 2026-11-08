import { Check, LoaderCircle, Trash2, X } from 'lucide-react';
import { Job, StudioLayer } from './api';

export type VariationBatch = { jobs: Job[]; layer: StudioLayer; documentId: string; sourceUrl: string; operation: string; appliedLayerId?: string; selectedJobId?: string };
export const variationActive = (job: Job) => ['queued', 'running', 'cancelling'].includes(job.status);

export function FillVariations({ batch, onChoose, onCancel, onRemove, onClose }: { batch: VariationBatch; onChoose: (job: Job) => void; onCancel: () => void; onRemove: () => void; onClose: () => void }) {
  const busy = batch.jobs.some(variationActive);
  return <section className="fill-variations" aria-label="Generated variations">
    <header><strong>{batch.jobs.length} variation{batch.jobs.length === 1 ? '' : 's'}</strong>{busy ? <button type="button" onClick={onCancel}>Cancel all</button> : <button type="button" aria-label="Close variation choices" onClick={onClose}><X size={14}/></button>}</header>
    <div className="fill-variation-grid">{batch.jobs.map((job, index) => <button type="button" key={job.id} aria-label={`Choose variation ${index + 1}`} aria-pressed={batch.selectedJobId === job.id} disabled={job.status !== 'completed' || !job.result?.asset_id} onClick={() => onChoose(job)}>
      <span className="fill-variation-preview">{job.status === 'completed' && job.result?.url ? <><img src={batch.sourceUrl} alt=""/><img src={job.result.url} alt={'Variation ' + (index + 1)}/>{batch.selectedJobId === job.id && <i><Check size={15}/></i>}</> : <span>{variationActive(job) ? <><LoaderCircle size={17} className="spin"/>{Math.round(job.progress)}%</> : job.status === 'failed' ? 'Failed' : 'Cancelled'}</span>}</span>
      <strong>{batch.selectedJobId === job.id ? 'Selected' : `Variation ${index + 1}`}</strong><small>{job.status === 'completed' ? 'Click to apply' : job.error || job.stage}</small>
    </button>)}</div>
    {batch.appliedLayerId && <button type="button" className="ps-wide" onClick={onRemove}><Trash2 size={13}/> Remove applied result</button>}
    <p className="ps-help">Choose a result to apply it on an editable layer. Choosing another replaces that result. Your original remains underneath.</p>
  </section>;
}
