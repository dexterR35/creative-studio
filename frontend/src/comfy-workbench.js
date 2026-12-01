// The original controllers keep their DOM and rendering state inside this document.
const studio = document.body.dataset.studio;
const keys = {camera:'orbit-camera-studio-v1',motion:'orbit-motion-studio-v1',scene:'orbit-scene-studio-v1'};
const send = (type, data = {}) => parent.postMessage({source:'creative-workbench',studio,type,...data}, location.origin);
let pendingDraft;
let pendingSource;
let stateStamp = '';
let sourceBusy = false;
let announced = false;
const main = document.querySelector('main');
const stop = document.getElementById('stop');
const status = document.getElementById('status');
const statusDetail = document.getElementById('status-detail');
const progress = document.getElementById('progress');

function mountLayout() {
  document.body.classList.add('generation-host');
  main.classList.add('generation-layout');
  const controls = document.createElement('section');
  controls.className = 'generation-controls';
  controls.setAttribute('aria-label','Generation controls');
  const navigation = document.createElement('div');
  navigation.id = 'studio-navigation';
  navigation.dataset.studioSlot = '';
  const fields = document.createElement('div');
  fields.className = 'generation-fields';
  const project = document.createElement('div');
  project.id = 'studio-project-controls';
  project.dataset.studioSlot = '';
  controls.append(navigation, fields);
  const results = document.createElement('section');
  results.className = 'creations-workspace';
  results.setAttribute('aria-label','Preview and results');
  const graphic = document.createElement('div');
  graphic.id = 'studio-generation';
  graphic.dataset.studioSlot = '';
  results.append(graphic);

  const move = (target, ...selectors) => {
    for (const selector of selectors) {
      const node = fields.querySelector(selector) || main.querySelector(selector);
      if (node) target.append(node);
    }
  };
  if (studio === 'motion') {
    move(fields,'.engine-bar','.motion-inputs','.motion-settings','#setup-error');
    move(results,'#preparation');
  } else if (studio === 'scene') {
    move(fields,'.source-tools','.inspector');
    move(results,'.composition');
  } else {
    move(fields,'.source-panel','.prompt-block','.control-panel','#setup-error');
    move(results,'.viewport-panel');
  }
  main.querySelector('#results').classList.add('results-grid','results-tiles');
  move(results,'.results-section');
  const render = main.querySelector('.render-bar');
  const actions = document.createElement('div');
  actions.className = 'generate-submit workbench-submit';
  move(actions,'#render','#generate','#export','#prepare','#export-workflow');
  fields.append(project, render, actions);
  main.prepend(controls, results);

  for (const selector of ['#dropzone','#video-drop','#image-drop']) {
    const zone = main.querySelector(selector);
    if (!zone) continue;
    zone.classList.add('image-dropzone');
    zone.querySelector('#upload-placeholder,.motion-placeholder')?.classList.add('image-dropzone-button');
  }
  if (studio === 'scene') bindFileDrop('source-file','Drop an image here');
  if (studio === 'motion') bindFileDrop('audio-file','Drop music here');

  const sourceHeading=main.querySelector(studio==='motion'?'#image-drop':studio==='scene'?'.source-tools .panel-heading':'.source-panel .panel-heading');
  const sourceSlot=document.createElement('div');
  sourceSlot.id='studio-source-controls';
  sourceSlot.dataset.studioSlot='';
  if(studio==='motion')sourceHeading.previousElementSibling.append(sourceSlot);
  else sourceHeading.append(sourceSlot);
  render.classList.add('workbench-status');
}

function bindFileDrop(id,title) {
  const input=document.getElementById(id);
  const zone=document.createElement('div');
  zone.className='image-dropzone';
  input.before(zone);
  if(input.parentElement.tagName==='LABEL')input.parentElement.replaceWith(zone);
  const trigger=document.createElement('button');
  trigger.type='button';trigger.className='image-dropzone-button';
  trigger.innerHTML='<span class="drop-upload-icon" aria-hidden="true"></span><strong></strong><span>or click to browse</span>';
  trigger.querySelector('strong').textContent=title;
  trigger.onclick=()=>{if(!input.disabled)input.click();};
  zone.append(input,trigger);
  zone.addEventListener('dragover',event=>{
    event.preventDefault();
    if(!input.disabled&&event.dataTransfer.types.includes('Files'))zone.classList.add('dragging');
  });
  zone.addEventListener('dragleave',event=>{if(!zone.contains(event.relatedTarget))zone.classList.remove('dragging');});
  zone.addEventListener('drop',event=>{
    event.preventDefault();zone.classList.remove('dragging');
    const file=event.dataTransfer.files[0];
    if(input.disabled||!file)return;
    if(id==='source-file'&&file.type&&!file.type.startsWith('image/')){send('error',{message:'Choose an image for the scene.'});return;}
    const picked=new DataTransfer();picked.items.add(file);input.files=picked.files;
    input.dispatchEvent(new Event('change',{bubbles:true}));
  });
}

mountLayout();

document.getElementById('results').addEventListener('click',event=>{
  const link=event.target.closest('a[data-preview]');
  if(!link||event.defaultPrevented||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
  event.preventDefault();
  send('preview',{kind:link.dataset.preview,url:link.href});
});

function publishActivity() {
  const active = !stop.hidden;
  const percent = parseFloat(progress?.style.width);
  const state = active ? {
    title:status.textContent.trim(), stage:statusDetail.textContent.trim(),
    progress:Number.isFinite(percent)?percent:null, canCancel:!stop.disabled,
  } : null;
  main.classList.toggle('workbench-running',active);
  const stamp = JSON.stringify(state);
  if (stamp!==stateStamp) {stateStamp=stamp;send('activity',{activity:state});}
}

const activityObserver = new MutationObserver(publishActivity);
activityObserver.observe(main.querySelector('.workbench-status'),{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['hidden','disabled','style']});
publishActivity();

function configure(draft) {
  if (!draft || studio !== 'motion') return;
  const engine = document.getElementById('engine');
  if (!window.creativeWorkbenchReady || !engine?.options.length || window.creativeWorkbench?.isBusy()) {pendingDraft = draft;return;}
  if (draft.engine && Array.from(engine.options).some(option=>option.value===draft.engine)) {
    engine.value = draft.engine;
    engine.dispatchEvent(new Event('change'));
  }
  if (draft.task) document.querySelector(`[data-task="${draft.task==='replace'?'replace':'animate'}"]`)?.click();
  pendingDraft = undefined;
}
async function sourceImage(assetId) {
  if (!window.creativeWorkbenchReady || !window.creativeWorkbench || window.creativeWorkbench.isBusy()) {pendingSource = assetId;return;}
  if (sourceBusy) return;
  sourceBusy = true;
  pendingSource = undefined;
  try {
    const response = await fetch('/api/v1/workbenches/source/'+encodeURIComponent(assetId),{method:'POST'});
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || 'Could not use this asset.');
    await window.creativeWorkbench.useImage({filename:result.name,subfolder:result.subfolder,type:'input'});
  } finally {sourceBusy=false;}
}

window.addEventListener('message',event=>{
  if (event.origin!==location.origin || event.source!==parent || event.data?.source!=='creative-studio') return;
  const message = event.data;
  if (message.type==='visibility') {
    window.creativeWorkbenchHidden = !message.visible;
    if (message.visible) window.dispatchEvent(new Event('resize'));
  }
  if (message.type==='configure') configure(message.draft);
  if (message.type==='source') void sourceImage(message.assetId).catch(error=>send('error',{message:error.message}));
  if (message.type==='cancel' && !stop.hidden && !stop.disabled) stop.click();
  if (message.type==='export-state') {
    send('state',{state:JSON.parse(localStorage.getItem(keys[studio])||'null')});
  }
});

function addLibraryButtons() {
  if (studio==='motion') return;
  for (const card of document.querySelectorAll('#results .result-card,#results .scene-result')) {
    if (card.querySelector('[data-library]')) continue;
    const link = card.querySelector('a[download]');
    if (!link) continue;
    const url = new URL(link.href,location.href);
    const media = Object.fromEntries(url.searchParams);
    const button = document.createElement('button');button.type='button';button.dataset.library='';button.textContent='Save to Library';
    button.onclick = async()=>{
      button.disabled=true;
      try {
        const response=await fetch('/api/v1/workbenches/import-image',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({media})});
        const asset=await response.json();if(!response.ok)throw new Error(asset.detail||'Could not save this image.');
        button.textContent='Saved to Library';send('asset',{asset});
      } catch(error) {button.disabled=false;send('error',{message:error.message});}
    };
    (card.querySelector('.result-buttons')||card).append(button);
  }
}

setInterval(()=>{
  if (!announced && window.creativeWorkbenchReady) {announced=true;send('ready');}
  if (pendingDraft) configure(pendingDraft);
  if (pendingSource && window.creativeWorkbench && !window.creativeWorkbench.isBusy()) void sourceImage(pendingSource).catch(error=>{pendingSource=undefined;send('error',{message:error.message});});
  addLibraryButtons();
},1500);
