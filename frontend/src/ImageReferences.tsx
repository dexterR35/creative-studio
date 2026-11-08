import { useCallback, useEffect, useRef, useState } from 'react';
import { ImagePlus, Plus, X } from 'lucide-react';
import { Asset, upload } from './api';
import { thumb } from './lazy';
import { ReferenceLibrary } from './ReferenceLibrary';
import { ImageDropzone } from './ImageDropzone';

export function ImageReferences({ label, value, onChange, assets, max = 4, disabled = false, libraryLabel, onError, onBusyChange }: { label: string; value: string[]; onChange: (ids: string[], firstImage?: Asset) => void; assets: Asset[]; max?: number; disabled?: boolean; libraryLabel?: string; onError: (message: string) => void; onBusyChange?: (busy: boolean) => void }) {
  const [busy, setBusy] = useState(false);
  const [libraryOpen, setLibraryOpen] = useState(false);
  const closeLibrary = useCallback(() => setLibraryOpen(false), []);
  const [uploaded, setUploaded] = useState<Asset[]>([]);
  const live = useRef(true);
  const pending = useRef(false);
  const latest = useRef({ value, onChange, onBusyChange }); latest.current = { value, onChange, onBusyChange };
  useEffect(() => { live.current = true; return () => { live.current = false; latest.current.onBusyChange?.(false); }; }, []);
  const add = async (files: File[]) => {
    if (pending.current || disabled || !files.length) return;
    pending.current = true; setBusy(true); latest.current.onBusyChange?.(true);
    try {
      const room = max === 1 ? 1 : max - latest.current.value.length;
      if (room <= 0) throw new Error('Remove a reference image before adding another.');
      if (files.length > room) throw new Error(`Choose up to ${room} more image${room === 1 ? '' : 's'}.`);
      for (const file of files) {
        const asset = await upload(file, file.name);
        if (!live.current) return;
        setUploaded(old => [...old, asset]);
        const first = max === 1 || !latest.current.value.length;
        const ids = max === 1 ? [asset.id] : [...latest.current.value, asset.id];
        latest.current.value = ids; latest.current.onChange(ids, first ? asset : undefined);
      }
    } catch (error) { if (live.current) onError((error as Error).message); }
    finally { pending.current = false; if (live.current) { setBusy(false); latest.current.onBusyChange?.(false); } }
  };
  const available = [...uploaded, ...assets.filter(asset => !uploaded.some(item => item.id === asset.id))];
  return <section className={'image-reference-picker' + (max === 1 ? ' single-reference' : '')} aria-label={label}>
    <div className="reference-heading"><span>{label}</span><div className="reference-heading-actions">{max > 1 && <small>{value.length}/{max}</small>}<button className="reference-library-add" type="button" aria-label={'Open ' + (libraryLabel || label) + ' library'} title="Add from image library" aria-haspopup="dialog" aria-expanded={libraryOpen} disabled={busy || disabled || max > 1 && value.length >= max} onClick={() => setLibraryOpen(true)}><Plus size={16}/></button></div></div>
    {value.length > 0 && <div className="reference-thumbnails">{value.map((id, index) => { const asset = available.find(item => item.id === id); return <div key={id} className="reference-thumbnail">{asset ? <img src={thumb(asset.url)} alt={`${label} ${index + 1}: ${asset.name}`}/> : <ImagePlus size={20}/>}<span>{max === 1 ? label : `Image ${index + 1}`}</span><button type="button" aria-label={`Remove ${label} ${index + 1}`} disabled={busy || disabled} onClick={() => onChange(value.filter(item => item !== id))}><X size={12}/></button></div>; })}</div>}
    {(max === 1 || value.length < max) && <ImageDropzone label={label} multiple={max > 1} maxFiles={max === 1 ? 1 : max - value.length} compact={max === 1 || value.length > 0} busy={busy} disabled={disabled} onFiles={add} onError={onError}/>}
    {libraryOpen && <ReferenceLibrary label={libraryLabel || label} assets={available.filter(asset => !value.includes(asset.id))} onClose={closeLibrary} onChoose={asset => { onChange(max === 1 ? [asset.id] : [...value, asset.id], max === 1 || !value.length ? asset : undefined); closeLibrary(); }}/>}
  </section>;
}
