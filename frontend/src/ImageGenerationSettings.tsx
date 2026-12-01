import { GenerationParams } from './api';
import { imageModelDefaults, imageModelSettings } from './image-models';

export function ImageGenerationSettings({ params, onChange }: { params: GenerationParams; onChange: (params: GenerationParams) => void }) {
  const settings = imageModelSettings(params.model, params.moss?.turbo);
  return <div className="image-generation-settings">
    <div className="label-row"><span>Generation settings</span><button type="button" className="text-button" onClick={() => onChange({ ...params, ...imageModelDefaults(params.model, params.moss?.turbo) })}>Use recommended</button></div>
    <div className="two-col">
      <label>Steps
        <input aria-label="Steps" aria-describedby="image-steps-help" type="number" required step="1" min={settings.steps.min} max={settings.steps.max} disabled={settings.steps.fixed} value={settings.steps.fixed ? settings.steps.recommended : Number.isFinite(params.steps) ? params.steps : ''} onChange={e => onChange({ ...params, steps: e.target.valueAsNumber })}/>
        <small id="image-steps-help" className="setting-help">{settings.steps.fixed ? `Fixed at ${settings.steps.recommended}` : `Recommended ${settings.steps.recommended} · Min ${settings.steps.min} · Max ${settings.steps.max}`}</small>
      </label>
      <label>Guidance
        {settings.guidance.unused
          ? <input aria-label="Guidance" aria-describedby="image-guidance-help" type="text" disabled value="Not used"/>
          : <input aria-label="Guidance" aria-describedby="image-guidance-help" type="number" required step=".5" min={settings.guidance.min} max={settings.guidance.max} value={Number.isFinite(params.guidance) ? params.guidance : ''} onChange={e => onChange({ ...params, guidance: e.target.valueAsNumber })}/>}
        <small id="image-guidance-help" className="setting-help">{settings.guidance.unused ? 'This model runs without guidance.' : `Recommended ${settings.guidance.recommended} · Min ${settings.guidance.min} · Max ${settings.guidance.max}`}</small>
      </label>
    </div>
    <p className="settings-range-note">Min/max values are the limits supported by Studio.</p>
    <label>Seed <span className="muted">−1 for random</span>
      <input aria-label="Seed" type="number" required min="-1" max="4294967295" step="1" value={Number.isFinite(params.seed) ? params.seed : ''} onChange={e => onChange({ ...params, seed: e.target.valueAsNumber })}/>
      <small className="setting-help">Min −1 · Max 4294967295</small>
    </label>
  </div>;
}
