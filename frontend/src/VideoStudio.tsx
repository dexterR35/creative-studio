import { GenerationEmpty, GenerationLayout, GenerationResultsHeading } from './GenerationLayout';
import { useEffect, useState } from 'react';
import { useSubmissionGuard } from './useSubmissionGuard';
import { Download, Film, Sparkles } from 'lucide-react';
import type { StudioTool } from './ToolSwitcher';
import type { FeatureVideoSettings } from './FeatureWorkspace';
import { ImagePlus, SlidersHorizontal, ChevronDown } from 'lucide-react';
import { ImageReferences } from './ImageReferences';
import { ModelPicker } from './ModelPicker';
import { api, Asset, Job, json, Model } from './api';
import { GenerationMotion, isActive } from './GenerationMotion';
import { ResultActions, ResultGrid, ResultPreview } from './ResultGrid';

type Props = ResultActions & { jobs: Job[]; assets: Asset[]; models: Model[]; onRefresh: () => Promise<void>; onModels: () => void; onToolChange:(tool:StudioTool)=>void; initialPrompt?:string;initialSettings?:FeatureVideoSettings };

export function VideoStudio({ jobs, assets, models, onRefresh, onModels, onToolChange, initialPrompt, initialSettings, ...actions }: Props) {
  const defaultModel = initialSettings?.model || 'h3';
  const defaultDuration = Math.min(initialSettings?.duration || 6, defaultModel === 'wan22-5b' ? 5 : defaultModel.startsWith('ltx25') ? 20 : 15);
  const [prompt, setPrompt] = useState(initialPrompt || 'A slow cinematic camera move through a sunlit forest, leaves swaying in a gentle breeze, natural light, smooth motion.');
  const [modelId, setModelId] = useState(defaultModel);
  const [size, setSize] = useState(initialSettings?.size||(initialSettings?.model?.startsWith('ltx25')?'1280x704':'768x512'));
  const [durationChoice, setDurationChoice] = useState(()=>[1,2,3,4,5,6,8,10,12,15,20].includes(defaultDuration)?String(defaultDuration):'custom');
  const [customDuration, setCustomDuration] = useState(String(defaultDuration));
  const [fps, setFps] = useState<24 | 25>(24);
  const [generateAudio, setGenerateAudio] = useState(initialSettings?.audio??true);
  const [uploadingFirst,setUploadingFirst]=useState(false); const [uploadingLast,setUploadingLast]=useState(false);
  const [seed, setSeed] = useState(-1);
  const [steps, setSteps] = useState(8);
  const [guidance, setGuidance] = useState(1);
  const [negativePrompt, setNegativePrompt] = useState('');
  const [guidance2, setGuidance2] = useState(1);
  const [flowShift, setFlowShift] = useState(3);
  const [sampler, setSampler] = useState('uni_pc');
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
  const isLtx = modelId.startsWith('ltx25');
  const isTurbo = modelId === 'ltx25-uncensored';
  const isWanI2V = modelId === 'wan22-i2v-lightning';
  const isWan = modelId === 'wan22-5b' || isWanI2V;
  const acceptsFirstFrame = !isLtx || isTurbo;
  const acceptsLastFrame = modelId === 'h3' || isWanI2V;
  const withAudio = generateAudio && !isWan;
  const maxDuration = isWanI2V ? 20 : isWan ? 5 : isLtx ? 20 : 15;
  const minDuration = isWanI2V ? .5 : .2;
  const outputFps = isWanI2V ? 16 : fps;
  const duration = Number(durationChoice === 'custom' ? customDuration : durationChoice);
  const validDuration = Number.isFinite(duration) && duration >= minDuration && duration <= maxDuration;
  const needsStartImage = isWanI2V && !asset;
  const durations = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20].filter(value => value <= maxDuration);
  const sizes = isWanI2V ? [
    ['832x480', 'Landscape · 832 × 480'], ['480x832', 'Portrait · 480 × 832'], ['640x640', 'Square · 640 × 640'],
    ['832x624', 'Landscape 4:3 · 832 × 624'], ['624x832', 'Portrait 3:4 · 624 × 832'], ['480x480', 'Preview · 480 × 480'],
  ] : isLtx ? [
    ...(isTurbo ? [['384x256', 'Preview · 384 × 256'], ['512x512', 'Square preview · 512 × 512']] : []),
    ['1280x704', 'Landscape · 1280 × 704'], ['704x1280', 'Portrait · 704 × 1280'],
    ['1024x576', 'Landscape · 1024 × 576'], ['576x1024', 'Portrait · 576 × 1024'], ['960x960', 'Square · 960 × 960'],
  ] : [
    ...(isWan || modelId === 'fasth3' ? [['384x256', 'Preview · 384 × 256']] : []),
    ['768x512', 'Landscape · 768 × 512'], ['512x768', 'Portrait · 512 × 768'], ['512x512', 'Square · 512 × 512'],
    ['1024x576', 'Wide · 1024 × 576'], ['576x1024', 'Tall · 576 × 1024'],
    ['1024x768', 'Large landscape · 1024 × 768'], ['768x1024', 'Large portrait · 768 × 1024'],
    ...(isWan ? [['1280x704', 'Wide · 1280 × 704'], ['704x1280', 'Tall · 704 × 1280']] : []),
  ];

  const pickModel = (id: string) => {
    const ltx = id.startsWith('ltx25');
    setModelId(id);
    setSize(ltx ? '1280x704' : id === 'wan22-i2v-lightning' ? '832x480' : '768x512');
    if (id === 'wan22-i2v-lightning') setSteps(6);
    if (id === 'ltx25') setAsset('');
    if (id !== 'h3' && id !== 'wan22-i2v-lightning') setLastFrame('');
    if (!ltx) setFps(24);
    const limit = id === 'wan22-5b' ? 5 : ltx || id === 'wan22-i2v-lightning' ? 20 : 15;
    if (duration > limit) {
      setDurationChoice(String(limit));
      setCustomDuration(String(limit));
    }
  };

  const submit = async () => {
    if (uploadingFirst || uploadingLast || serviceState !== 'ready' || !model?.runnable || !validDuration || !prompt.trim() || needsStartImage) return;
    await submission.run(async () => {
    try {
      const [width, height] = size.split('x').map(Number);
      const job = await api<Job>('/videos', json('POST', {
        model: modelId, prompt, width, height, duration, fps: outputFps, generate_audio: withAudio, seed,
        asset_id: acceptsFirstFrame ? asset || null : null, last_frame_id: acceptsLastFrame ? lastFrame || null : null,
        ...(isTurbo ? {steps:asset?Math.max(8,steps):steps,guidance,negative_prompt:negativePrompt} : {}),
        ...(isWanI2V ? {steps, guidance, guidance_2: guidance2, flow_shift: flowShift, sampler, negative_prompt: negativePrompt} : {}),
      }));
      setSelected(job.id);
      await onRefresh();
    } catch (error) {
      actions.onError((error as Error).message);
    }
    });
  };

  return <><GenerationLayout tool="video" onToolChange={onToolChange} controls={
      <form className="generation-form" onSubmit={event => { event.preventDefault(); void submit(); }}>
        <ModelPicker label="Model" models={models.filter(m => m.task === 'video').sort((a, b) => a.id === 'ltx25' ? -1 : b.id === 'ltx25' ? 1 : 0)} value={modelId} onChange={pickModel}/>
        {serviceState === 'restart' && <div className="notice" role="status">Studio needs to restart to enable the new video settings. This page will reconnect automatically and keep your settings.</div>}
        {serviceState === 'offline' && <div className="notice" role="status">Reconnecting to Studio… Your video settings will stay here.</div>}
        {acceptsFirstFrame&&<><div className="direction-heading">REFERENCE FRAMES</div><div className="video-reference-grid"><ImageReferences label="Start frame" libraryLabel="First frame" value={asset?[asset]:[]} onChange={ids=>setAsset(ids[0]||'')} assets={assets} max={1} onError={actions.onError} onBusyChange={setUploadingFirst}/>{acceptsLastFrame&&<ImageReferences label="End frame" libraryLabel="Last frame" value={lastFrame?[lastFrame]:[]} onChange={ids=>setLastFrame(ids[0]||'')} assets={assets} max={1} onError={actions.onError} onBusyChange={setUploadingLast}/>}</div></>}
        <button type="button" className="director-launch" onClick={()=>onToolChange('cinema')}><Film size={14}/><span>Art director<small>Camera, lighting & shot planning</small></span><Sparkles size={13}/></button>
        <label className="video-prompt-label">PROMPT<div className="prompt-composer"><textarea aria-label="Describe the scene" className="prompt-input" required maxLength={4000} value={prompt} onChange={event => setPrompt(event.target.value)}/></div></label>
        <div className="video-quick-settings">
          <label>Duration<select aria-label="Video duration" value={durationChoice} onChange={event => { if (event.target.value === 'custom' && durationChoice !== 'custom') setCustomDuration(String(duration)); setDurationChoice(event.target.value); }}>{durations.map(seconds => <option key={seconds} value={seconds}>{seconds} s</option>)}<option value="custom">Custom…</option></select></label>
          <label>Size<select aria-label="Resolution" value={size} onChange={event => setSize(event.target.value)}>{sizes.map(([value,label]) => <option key={value} value={value} title={label}>{value.replace('x',' × ')}</option>)}</select></label>
          <label>Sound<select aria-label="Video sound" disabled={isWan} value={withAudio ? 'audio' : 'silent'} onChange={event => setGenerateAudio(event.target.value === 'audio')}><option value="audio">On</option><option value="silent">Off</option></select></label>
        </div>
        {durationChoice === 'custom' && <label>Custom duration · seconds<input aria-label="Custom video duration" type="number" required min={minDuration} max={maxDuration} step=".1" value={customDuration} onChange={event => setCustomDuration(event.target.value)}/><small className="setting-help">Min {minDuration} · Max {maxDuration} seconds</small></label>}
        {!validDuration && <p className="error-text">Choose a duration from {minDuration} to {maxDuration} seconds.</p>}
        <details className="advanced-settings"><summary><SlidersHorizontal size={14}/><span>More settings · {outputFps} fps</span><ChevronDown size={13}/></summary>
        <div className="two-col">
          {isTurbo&&<><label>Steps<select aria-label="Video sampling steps" value={asset?Math.max(8,steps):steps} onChange={event=>setSteps(Number(event.target.value))}>{(asset?[8,10,12,16]:[4,6,8,10,12,16]).map(value=><option key={value} value={value}>{value}</option>)}</select></label><label>Guidance<input aria-label="Video guidance" type="number" min="1" max="4" step=".5" value={guidance} onChange={event=>setGuidance(Number(event.target.value))}/></label></>}
          {isWanI2V&&<><label>Steps<select aria-label="Video sampling steps" value={steps} onChange={event=>setSteps(Number(event.target.value))}>{[4,5,6,8,10,12].map(value=><option key={value} value={value}>{value}</option>)}</select></label>
            <label>Flow shift<input aria-label="Flow shift" type="number" min="1" max="15" step=".5" value={flowShift} onChange={event=>setFlowShift(Number(event.target.value))}/></label>
            <label>Guidance · high noise<input aria-label="High-noise guidance" type="number" min="1" max="10" step=".5" value={guidance} onChange={event=>setGuidance(Number(event.target.value))}/></label>
            <label>Guidance · low noise<input aria-label="Low-noise guidance" type="number" min="1" max="10" step=".5" value={guidance2} onChange={event=>setGuidance2(Number(event.target.value))}/></label>
            <label>Sampler<select aria-label="Sampler" value={sampler} onChange={event=>setSampler(event.target.value)}><option value="uni_pc">UniPC</option><option value="euler">Euler</option><option value="dpmpp_2m">DPM++ 2M</option><option value="deis">DEIS</option><option value="res_multistep">Res multistep</option></select></label></>}
          {isWanI2V ? <label>Frame rate<select aria-label="Video frame rate" disabled value={16}><option value={16}>16 fps</option></select></label> : <label>Frame rate<select aria-label="Video frame rate" disabled={!isLtx} value={fps} onChange={event => setFps(Number(event.target.value) as 24 | 25)}><option value={24}>24 fps</option>{isLtx && <option value={25}>25 fps</option>}</select></label>}

        </div>
        {isTurbo&&<><label>Negative prompt<textarea value={negativePrompt} maxLength={4000} onChange={event=>setNegativePrompt(event.target.value)} placeholder="Optional unwanted details"/></label><p className="small muted">Use [VISUAL], [SPEECH] and [SOUNDS] sections to direct the scene, dialogue and sound. The adapters are already merged into this model.</p></>}
        {isWanI2V&&<><label>Negative prompt<textarea value={negativePrompt} maxLength={4000} onChange={event=>setNegativePrompt(event.target.value)} placeholder="Empty uses the Wan default negative prompt"/></label><p className="small muted">At guidance 1 (Lightning default) the negative prompt has no effect; raise guidance to use it. Steps are split between the high- and low-noise experts at the 0.9 boundary.</p></>}
        <label>Seed <span>−1 for random</span><input type="number" min="-1" max="4294967295" value={seed} onChange={event => setSeed(Number(event.target.value))}/></label>
        <p className="small muted">{validDuration ? `${duration} seconds requested · ` : ''}{outputFps} fps · {withAudio ? 'With audio' : 'Silent output'}. The final duration follows the model’s supported frame count.</p>
        </details><div className="generate-submit">
        {!model?.runnable ? <button type="button" className="primary full" onClick={onModels}><Download size={16}/> Set up {model?.family || 'video model'}</button> : <button className="primary full generate-button" disabled={busy || uploadingFirst || uploadingLast || serviceState !== 'ready' || !prompt.trim() || !validDuration || needsStartImage}><Sparkles size={16}/>{busy ? 'Queuing…' : serviceState === 'checking' ? 'Checking Studio…' : needsStartImage ? 'Add a start frame' : 'Generate video'}</button>}
        </div>
      </form>}>
      <GenerationResultsHeading title="Creations" count={history.length}><span className="pill">{model?.name || 'Video'}</span></GenerationResultsHeading>
      {current && <div className="live-generation"><GenerationMotion job={current} onCancel={() => actions.onCancel?.(current)}/></div>}
      {history.length ? <ResultGrid jobs={history.filter(j => j.id !== current?.id)} assets={assets} {...actions} onSelect={setPreview}/> : <GenerationEmpty icon={Film} title="A scene waiting to happen.">Describe a moment or start with one of your images.</GenerationEmpty>}
    </GenerationLayout>
    {preview && <ResultPreview job={preview} onClose={() => setPreview(null)}/>}
  </>;
}
