import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Search, X } from 'lucide-react';
import { Asset } from './api';
import { ProgressiveGrid, thumb } from './lazy';

/** Mounted only while open: closed pickers create no library cards or image requests. */
export function ReferenceLibrary({ assets, onChoose, onClose, label }: { assets: Asset[]; onChoose: (asset: Asset) => void; onClose: () => void; label: string }) {
  const [query, setQuery] = useState('');
  const dialog = useRef<HTMLDivElement>(null), search = useRef<HTMLInputElement>(null);
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    search.current?.focus();
    const key = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); onClose(); }
      if (event.key === 'Tab') {
        const controls = Array.from(dialog.current?.querySelectorAll<HTMLElement>('button:not(:disabled),input') || []);
        const first = controls[0], last = controls.at(-1);
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
      }
    };
    document.addEventListener('keydown', key, true);
    return () => { document.removeEventListener('keydown', key, true); previous?.focus(); };
  }, [onClose]);
  const filtered = assets.filter(asset => asset.name.toLowerCase().includes(query.trim().toLowerCase()));
  return createPortal(<div className="reference-library-backdrop" onClick={onClose}>
    <div ref={dialog} className="reference-library" role="dialog" aria-modal="true" aria-label={label + ' library'} onClick={event => event.stopPropagation()}>
      <header><div><h2>Image library</h2><p>Choose an image for {label.toLowerCase()}.</p></div><button type="button" aria-label="Close image library" onClick={onClose}><X size={19}/></button></header>
      <label className="reference-library-search"><Search size={17}/><input ref={search} aria-label="Search library images" placeholder="Search images…" value={query} onChange={event => setQuery(event.target.value)}/><small>{filtered.length}</small></label>
      <div className="reference-library-content"><ProgressiveGrid key={query} items={filtered} className="reference-library-grid" render={asset => <button type="button" key={asset.id} aria-label={'Use ' + asset.name} onClick={() => onChoose(asset)}><span><img src={thumb(asset.url)} alt="" loading="lazy" decoding="async"/></span><strong>{asset.name}</strong><small>{asset.width} × {asset.height}</small></button>}/>{!filtered.length && <p className="reference-library-empty">{query ? 'No images match your search.' : 'No more library images. Upload an image to get started.'}</p>}</div>
    </div>
  </div>, document.body);
}
