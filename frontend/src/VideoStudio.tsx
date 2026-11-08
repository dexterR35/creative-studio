import { useEffect, useState } from 'react';
import { useSubmissionGuard } from './useSubmissionGuard';
import { Download, Film, Sparkles } from 'lucide-react';
import { ToolSwitcher, StudioTool } from './ToolSwitcher';
import type { FeatureVideoSettings } from './FeatureWorkspace';
import { ImagePlus, SlidersHorizontal, ChevronDown } from 'lucide-react';
import { ImageReferences } from './ImageReferences';
import { ModelPicker } from './ModelPicker';
import { api, Asset, Job, json, Model } from './api';
import { GenerationMotion, isActive } from './GenerationMotion';
import { ResultActions, ResultGrid, ResultPreview } from './ResultGrid';

type Props = ResultActions & { jobs: Job[]; assets: Asset[]; models: Model[]; onRefresh: () => Promise<void>; onModels: () => void; onToolChange:(tool:StudioTool)=>void; initialPrompt?:string;initialSettings?:FeatureVideoSettings };

export function VideoStudio({ jobs, assets, models, onRefresh, onModels, onToolChange, initialPrompt, initialSettings, ...actions }: Props) {
  const [prompt, setPrompt] = useState(initialPrompt || 'A slow cinematic camera move through a sunlit forest, leaves swaying in a gentle breeze, natural light, smooth motion.');
  const [modelId, setModelId] = useState(initialSettings?.model==='ltx25'?'ltx25':'h3');
  const [size, setSize] = useState(initialSettings?.size||(initialSettings?.model==='ltx25'?'1280x704':'768x512'));
  const [durationChoice, setDurationChoice] = useState(()=>{const value=initialSettings?.duration||6;return [1,2,3,4,5,6,8,10,12,15,20].includes(value)?String(value):'custom';});
  const [customDuration, setCustomDuration] = useState(String(initialSettings?.duration||6));
  const [fps, setFps] = useState<24 | 25>(24);
  const [generateAudio, setGenerateAudio] = useState(initialSettings?.audio??true);
  const [uploadingFirst,setUploadingFirst]=useState(false); const [uploadingLast,setUploadingLast]=useState(false);
  const [seed, setSeed] = useState(-1);
  const [asset, setAsset] = useState(initialSettings?.assetId||'');
  const [lastFrame, setLastFrame] = useState('');
  const submission = useSubmissionGuard();
  const busy = submission.disabled;
  const [serviceState, setServiceState] = useState<'checking' | 'ready' | 'restart' | 'offline'>('checking');
  useEffect(() => {
    let mounted = true;
    let checking = false;
    let retryTimer: number | undefined;
    const check = () => {
      if (!mounted || checking) return;
      checking = true;
      if (retryTimer !== undefined) { window.clearTimeout(retryTimer); retryTimer = undefined; }
      void api<{video_settings_version?: number}>('/health').then(health => {
        if (!mounted) return;
        const ready = (health.video_settings_version ?? 0) >= 1;
        setServiceState(ready ? 'ready' : 'restart');
        if (!ready) retryTimer = window.setTimeout(check, 4000);
      }).catch(() => {
        if (!mounted) return;
        setServiceState('offline');
        retryTimer = window.setTimeout(check, 4000);
      }).finally(() => { checking = false; });
    };
    check();
    window.addEventListener('focus', check);
    return () => { mounted = false; window.removeEventListener('focus', check); if (retryTimer !== undefined) window.clearTimeout(retryTimer); };
  }, []);
  const [selected, setSelected] = useState<string | null>(null);
  const [preview, setPreview] = useState<Job | null>(null);
  const history = jobs.filter(j => j.type === 'video').sort((a, b) => b.created_at.localeCompare(a.created_at));
  const current = history.find(j => j.id === selected && isActive(j)) || history.find(isActive);
  const model = models.find(m => m.id === modelId);
  const isLtx = modelId === 'ltx25';
  const maxDuration = isLtx ? 20 : 15;
  const duration = Number(durationChoice === 'custom' ? customDuration : durationChoice);
  const validDuration = Number.isFinite(duration) && duration >= .2 && duration <= maxDuration;
  const durations = isLtx ? [1, 2, 3, 5, 6, 8, 10, 12, 15, 20] : [1, 2, 3, 4, 5, 6, 8, 10, 12, 15];
  const sizes = isLtx ? [
    ['1280x704', 'Landscape · 1280 × 704'], ['704x1280', 'Portrait · 704 × 1280'],
    ['1024x576', 'Landscape · 1024 × 576'], ['576x1024', 'Portrait · 576 × 1024'], ['960x960', 'Square · 960 × 960'],
  ] : [
    ['768x512', 'Landscape · 768 × 512'], ['512x768', 'Portrait · 512 × 768'], ['512x512', 'Square · 512 × 512'],
    ['1024x576', 'Wide · 1024 × 576'], ['576x1024', 'Tall · 576 × 1024'],
    ['1024x768', 'Large landscape · 1024 × 768'], ['768x1024', 'Large portrait · 768 × 1024'],
  ];

  const pickModel = (id: string) => {
    const ltx = id === 'ltx25';
    setModelId(id);
    setSize(ltx ? '1280x704' : '768x512');
    if (ltx) { setAsset(''); setLastFrame(''); }
    else setFps(24);
    if (duration > (ltx ? 20 : 15)) {
      setDurationChoice('15');
      setCustomDuration('15');
    }
  };

  const submit = async () => {
    if (uploadingFirst || uploadingLast || serviceState !== 'ready' || !model?.runnable || !validDuration || !prompt.trim()) return;
    await submission.run(async () => {
    try {
      const [width, height] = size.split('x').map(Number);
      const job = await api<Job>('/videos', json('POST', {
        model: modelId, prompt, width, height, duration, fps, generate_audio: generateAudio, seed,
        asset_id: isLtx ? null : asset || null, last_frame_id: isLtx ? null : lastFrame || null,
      }));
      setSelected(job.id);
      await onRefresh();
    } catch (error) {
      actions.onError((error as Error).message);
    }
    });
  };

  return <div className="generator-layout creative-layout">
    <section className="panel generation-controls">
      <ToolSwitcher tool="video" onChange={onToolChange}/>
      <form className="generation-form" onSubmit={event => { event.preventDefault(); void submit(); }}>
        <ModelPicker label="Model" models={models.filter(m => m.task === 'video').sort((a, b) => a.id === 'ltx25' ? -1 : b.id === 'ltx25' ? 1 : 0)} value={modelId} onChange={pickModel}/>
        {serviceState === 'restart' && <div className="notice" role="status">Studio needs to restart to enable the new video settings. This page will reconnect automatically and keep your settings.</div>}
        {serviceState === 'offline' && <div className="notice" role="status">Reconnecting to Studio… Your video settings will stay here.</div>}
        {!isLtx&&<><div className="direction-heading">REFERENCE FRAMES</div><div className="video-reference-grid"><ImageReferences label="Start frame" libraryLabel="First frame" value={asset?[asset]:[]} onChange={ids=>setAsset(ids[0]||'')} assets={assets} max={1} onError={actions.onError} onBusyChange={setUploadingFirst}/><ImageReferences label="End frame" libraryLabel="Last frame" value={lastFrame?[lastFrame]:[]} onChange={ids=>setLastFrame(ids[0]||'')} assets={assets} max={1} onError={actions.onError} onBusyChange={setUploadingLast}/></div></>}
        <button type="button" className="director-launch" onClick={()=>onToolChange('cinema')}><Film size={14}/><span>Art director<small>Camera, lighting & shot planning</small></span><Sparkles size={13}/></button>
        <label className="video-prompt-label">PROMPT<div className="prompt-composer"><textarea aria-label="Describe the scene" className="prompt-input" required maxLength={4000} value={prompt} onChange={event => setPrompt(event.target.value)}/></div></label>
        <div className="video-quick-settings">
          <label>Duration<select aria-label="Video duration" value={durationChoice} onChange={event => { if (event.target.value === 'custom' && durationChoice !== 'custom') setCustomDuration(String(duration)); setDurationChoice(event.target.value); }}>{durations.map(seconds => <option key={seconds} value={seconds}>{seconds} s</option>)}<option value="custom">Custom…</option></select></label>
          <label>Size<select aria-label="Resolution" value={size} onChange={event => setSize(event.target.value)}>{sizes.map(([value,label]) => <option key={value} value={value} title={label}>{value.replace('x',' × ')}</option>)}</select></label>
          <label>Sound<select aria-label="Video sound" value={generateAudio ? 'audio' : 'silent'} onChange={event => setGenerateAudio(event.target.value === 'audio')}><option value="audio">On</option><option value="silent">Off</option></select></label>
        </div>
        {durationChoice === 'custom' && <label>Custom duration · seconds<input aria-label="Custom video duration" type="number" required min=".2" max={maxDuration} step=".1" value={customDuration} onChange={event => setCustomDuration(event.target.value)}/><small className="setting-help">Min 0.2 · Max {maxDuration} seconds</small></label>}
        {!validDuration && <p className="error-text">Choose a duration from 0.2 to {maxDuration} seconds.</p>}
        <details className="advanced-settings"><summary><SlidersHorizontal size={14}/><span>More settings · {fps} fps</span><ChevronDown size={13}/></summary>
        <div className="two-col">
          <label>Frame rate<select aria-label="Video frame rate" disabled={!isLtx} value={fps} onChange={event => setFps(Number(event.target.value) as 24 | 25)}><option value={24}>24 fps</option>{isLtx && <option value={25}>25 fps</option>}</select></label>

        </div>
        <label>Seed <span>−1 for random</span><input type="number" min="-1" max="4294967295" value={seed} onChange={event => setSeed(Number(event.target.value))}/></label>
        <p className="small muted">{validDuration ? `${duration} seconds requested · ` : ''}{fps} fps · {generateAudio ? 'With audio' : 'Silent output'}. The final duration follows the model’s supported frame count.{!isLtx && ' H3 uses 24 fps.'}</p>
        </details><div className="generate-submit">
        {!model?.runnable ? <button type="button" className="primary full" onClick={onModels}><Download size={16}/> Set up {isLtx ? 'LTX-2.5' : 'H3'}</button> : <button className="primary full generate-button" disabled={busy || uploadingFirst || uploadingLast || serviceState !== 'ready' || !prompt.trim() || !validDuration}><Sparkles size={16}/>{busy ? 'Queuing…' : serviceState === 'checking' ? 'Checking Studio…' : 'Generate video'}</button>}
        </div>
      </form>
    </section>
    <section className="creations-workspace">
      <header className="creations-heading"><div><h1>Creations <span>{history.length}</span></h1></div><span className="pill">{model?.name || 'Video'}</span></header>
      {current && <div className="live-generation"><GenerationMotion job={current} onCancel={() => actions.onCancel?.(current)}/></div>}
      {history.length ? <ResultGrid jobs={history.filter(j => j.id !== current?.id)} assets={assets} {...actions} onSelect={setPreview}/> : <div className="creations-empty"><Film size={40}/><h2>A scene waiting to happen.</h2><p>Describe a moment or start with one of your images.</p></div>}
    </section>
    {preview && <ResultPreview job={preview} onClose={() => setPreview(null)}/>}
  </div>;
}
