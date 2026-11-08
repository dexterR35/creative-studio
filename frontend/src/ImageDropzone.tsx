import { useRef, useState } from 'react';
import { LoaderCircle, Upload, X } from 'lucide-react';
import './ImageDropzone.css';

type Props = {
  label: string;
  onFiles: (files: File[]) => void | Promise<void>;
  onError: (message: string) => void;
  multiple?: boolean;
  maxFiles?: number;
  busy?: boolean;
  disabled?: boolean;
  compact?: boolean;
  preview?: { url: string; name: string };
  onRemove?: () => void;
};

/** Shared upload, validation and drag feedback for every Studio image input. */
export function ImageDropzone({ label, onFiles, onError, multiple = false, maxFiles = multiple ? 4 : 1,
  busy = false, disabled = false, compact = false, preview, onRemove }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const dragDepth = useRef(0);
  const pending = useRef(false);
  const [dragging, setDragging] = useState(false);
  const [working, setWorking] = useState(false);
  const locked = busy || disabled || working;
  const add = async (files: File[]) => {
    if (locked || pending.current || !files.length) return;
    pending.current = true;
    try {
      if (files.length > maxFiles) throw new Error(`Choose up to ${maxFiles} image${maxFiles === 1 ? '' : 's'} at a time.`);
      for (const file of files) {
        if (file.size > 30 * 1024 * 1024) throw new Error('Choose an image smaller than 30 MB.');
        if (file.type && !/^image\/(png|jpeg|webp|tiff)$/.test(file.type)) throw new Error('Choose a PNG, JPG, WebP or TIFF image.');
      }
      setWorking(true);
      await onFiles(files);
    } catch (error) { onError((error as Error).message); }
    finally { pending.current = false; setWorking(false); if (input.current) input.current.value = ''; }
  };
  return <div className={'image-dropzone' + (compact ? ' compact' : '') + (preview ? ' has-preview' : '') + (dragging && !locked ? ' dragging' : '')} aria-busy={busy || working}
    onDragEnter={event => { event.preventDefault(); if (event.dataTransfer.types.includes('Files')) { dragDepth.current++; setDragging(true); } }}
    onDragOver={event => { event.preventDefault(); event.dataTransfer.dropEffect = locked ? 'none' : 'copy'; }}
    onDragLeave={event => { event.preventDefault(); dragDepth.current = Math.max(0, dragDepth.current - 1); if (!dragDepth.current) setDragging(false); }}
    onDrop={event => { event.preventDefault(); event.stopPropagation(); dragDepth.current = 0; setDragging(false); void add(Array.from(event.dataTransfer.files)); }}>
    <input ref={input} hidden type="file" accept="image/png,image/jpeg,image/webp,image/tiff" multiple={multiple} aria-label={'Upload ' + label} disabled={locked} onChange={event => void add(Array.from(event.target.files || []))}/>
    {preview ? <><img src={preview.url} alt={preview.name}/>{onRemove && <button type="button" className="image-dropzone-remove" aria-label={'Remove ' + label} disabled={locked} onClick={onRemove}><X size={15}/></button>}<button type="button" className="image-dropzone-replace" disabled={locked} onClick={() => input.current?.click()}>{busy || working ? 'Uploading…' : 'Replace image'}</button></> :
      <button type="button" className="image-dropzone-button" disabled={locked} onClick={() => input.current?.click()}>
        {busy || working ? <LoaderCircle size={26} className="spin"/> : <Upload size={26}/>}
        <strong>{busy || working ? 'Uploading…' : dragging ? 'Drop to upload' : multiple ? 'Drop images here' : 'Drop an image here'}</strong>
        <span>or click to browse</span><small>PNG, JPG, WebP, TIFF · up to 30 MB{multiple ? ' each' : ''}</small>
      </button>}
  </div>;
}
