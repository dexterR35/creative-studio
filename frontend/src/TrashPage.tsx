import { useState } from 'react';
import { AlertTriangle, LoaderCircle, RotateCcw, Trash2, X } from 'lucide-react';
import { Asset, Job } from './api';
import { ProgressiveGrid, thumb } from './lazy';

export type Removed = { jobs: number; images: number; videos: number; kept: number; documents?: number; asset_ids?: string[]; job_ids?: string[] };
type Item = { kind: 'jobs' | 'assets'; id: string; title: string; detail: string; media?: string; video?: boolean };

export function TrashPage({ trash, onRestore, onEmpty }: { trash: { jobs: Job[]; assets: Asset[] }; onRestore: (kind: 'jobs' | 'assets', id: string) => void; onEmpty: () => Promise<Removed | undefined> }) {
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<Removed | null>(null);
  const items: Item[] = [
    ...trash.jobs.map(job => ({ kind: 'jobs' as const, id: job.id, title: job.payload.prompt || 'Creation', detail: `${job.type} · ${job.status}`, media: job.result?.url ? (job.type === 'video' ? job.result.url : thumb(job.result.url)) : undefined, video: job.type === 'video' })),
    ...trash.assets.map(asset => ({ kind: 'assets' as const, id: asset.id, title: asset.name, detail: `${asset.width} × ${asset.height}`, media: thumb(asset.url) })),
  ];
  const empty = async () => {
    setBusy(true);
    try { const result = await onEmpty(); if (result) { setDone(result); setConfirm(false); } } finally { setBusy(false); }
  };
  return <>
    <div className="page-heading"><div><div className="eyebrow">ROOM TO CHANGE YOUR MIND</div><h1>Trash <span className="count-chip">{items.length}</span></h1><p>Restore removed creations anytime, or empty Trash to free up space.</p></div>
      <button className="danger-button" disabled={!items.length || busy} onClick={() => { setDone(null); setConfirm(true); }}><Trash2 size={15}/> Empty Trash</button></div>
    {done && <div className="trash-result" role="status"><Trash2 size={15}/><span>Permanently deleted {done.images} image{done.images === 1 ? '' : 's'}, {done.videos} video{done.videos === 1 ? '' : 's'} and {done.jobs} job{done.jobs === 1 ? '' : 's'} from the app and disk.{done.documents ? ` Updated ${done.documents} project${done.documents === 1 ? '' : 's'} to remove deleted images.` : ''}</span><button aria-label="Dismiss" onClick={() => setDone(null)}><X size={14}/></button></div>}
    {items.length ? <ProgressiveGrid className="trash-grid" items={items} render={item =>
      <article className="trash-card" key={item.kind + item.id}>
        <div className="trash-media">{item.media ? (item.video ? <video src={item.media + '#t=0.01'} preload="metadata" muted/> : <img src={item.media} alt="" loading="lazy" decoding="async"/>) : <Trash2 size={22}/>}</div>
        <div className="trash-meta"><strong title={item.title}>{item.title}</strong><small>{item.detail}</small></div>
        <button onClick={() => onRestore(item.kind, item.id)}><RotateCcw size={13}/> Restore</button>
      </article>}/>
      : <div className="empty"><Trash2 size={36}/><h2>Nothing in Trash</h2><p>Removed images and videos can be restored here.</p></div>}
    {confirm && <div className="modal-shade" onClick={() => !busy && setConfirm(false)}>
      <section role="alertdialog" aria-modal="true" aria-labelledby="empty-title" className="modal panel padded confirm-modal" onClick={e => e.stopPropagation()}>
        <span className="confirm-icon"><AlertTriangle size={20}/></span>
        <h2 id="empty-title">Empty Trash?</h2>
        <p>This permanently deletes {items.length} item{items.length === 1 ? '' : 's'} from your computer. You can’t undo this.</p>
        <p className="muted small">All trashed images and videos are deleted, including thumbnails and temporary copies. Images used in projects are removed from their layers and undo history too.</p>
        <div className="confirm-actions"><button disabled={busy} onClick={() => setConfirm(false)}>Cancel</button><button className="danger-button solid" disabled={busy} onClick={() => void empty()}>{busy ? <LoaderCircle size={15} className="spin"/> : <Trash2 size={15}/>} Delete permanently</button></div>
      </section></div>}
  </>;
}
