import { sourceArtifacts } from './freefield-catalog';

export function SourceRequirements({ids}:{ids:number[]}){
 return <details className="source-requirements"><summary>Source model files · {ids.length} references</summary><p>File sizes are storage references, not GPU memory measurements. These files are not downloaded by this setup.</p><div>{ids.map(id=>{const file=sourceArtifacts[id];return <article key={id}><div><a href={'https://huggingface.co/'+file.repo+'/blob/main/'+file.file.split('/').map(encodeURIComponent).join('/')} target="_blank" rel="noreferrer">{file.file.split('/').pop()}</a><small>{file.repo} · {file.license||'Check model license'}</small></div><span>{file.gb??'—'} GB</span></article>;})}</div></details>;
}
