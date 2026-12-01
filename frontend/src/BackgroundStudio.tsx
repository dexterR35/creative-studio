import { useState } from 'react';
import { ArrowRight, Eraser } from 'lucide-react';
import type { Asset } from './api';
import { GenerationEmpty, GenerationLayout, GenerationResultsHeading, SourceImagePreview } from './GenerationLayout';
import { ImageReferences } from './ImageReferences';
import type { StudioTool } from './ToolSwitcher';

type Props = {
  assets: Asset[];
  onEditor: (asset: Asset) => Promise<unknown>;
  onError: (message: string) => void;
  onToolChange: (tool: StudioTool) => void;
};

export function BackgroundStudio({assets,onEditor,onError,onToolChange}:Props) {
  const [source,setSource]=useState<Asset>();
  const [uploading,setUploading]=useState(false);
  const [opening,setOpening]=useState(false);

  const open=async()=>{
    if (!source||uploading||opening) return;
    setOpening(true);
    try { await onEditor(source); }
    catch (error) { onError((error as Error).message); }
    finally { setOpening(false); }
  };

  return <GenerationLayout tool="remove-bg" onToolChange={onToolChange} controls={<>
    <ImageReferences label="Source image" value={source?[source.id]:[]} max={1} assets={assets}
      onChange={(ids,asset)=>setSource(ids.length?(asset||assets.find(item=>item.id===ids[0])):undefined)}
      disabled={opening} onError={onError} onBusyChange={setUploading}/>
    <p className="small muted">In Image Editor, select the image layer and choose Remove background to run BiRefNet.</p>
    <div className="generate-submit"><button type="button" className="primary full" disabled={!source||uploading||opening} onClick={()=>void open()}>
      {opening?'Opening…':'Open in Image Editor'} <ArrowRight size={15}/>
    </button></div>
  </>}>
    <GenerationResultsHeading title="Source preview"/>
    {source?<div className="comparison-card"><SourceImagePreview url={source.url} alt={source.name}/></div>
      :<GenerationEmpty icon={Eraser} title="Choose an image">Drop a file or pick an image from your library.</GenerationEmpty>}
  </GenerationLayout>;
}
