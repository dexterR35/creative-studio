import { useEffect, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight } from 'lucide-react';

export type PageInfo = { page:number; page_size:number; total:number; total_pages:number; start:number; end:number };
export type AnalyticsTableKey = 'models'|'configurations'|'recent'|'downloads';

export function TablePagination({ label, info, busy, onPage, onSize }: { label:string; info?:PageInfo; busy:boolean; onPage:(page:number)=>void; onSize:(size:number)=>void }) {
  const [target,setTarget] = useState('1');
  const navigation=useRef<HTMLElement>(null), userNavigation=useRef(false);
  useEffect(()=>{
    setTarget(String(info?.page||1));
    if(userNavigation.current){navigation.current?.closest('.analytics-section')?.scrollIntoView({block:'start'});userNavigation.current=false;}
  },[info?.page,info?.page_size]);
  if(!info)return null;
  const first=info.page<=1, last=info.page>=info.total_pages;
  const choosePage=(page:number)=>{if(page!==info.page){userNavigation.current=true;onPage(page);}};
  const chooseSize=(size:number)=>{if(size!==info.page_size){userNavigation.current=true;onSize(size);}};
  return <nav ref={navigation} className="table-pagination" aria-label={label+' pagination'}>
    <span className="table-pagination-count" aria-live="polite">{info.start.toLocaleString('en-US')}–{info.end.toLocaleString('en-US')} of {info.total.toLocaleString('en-US')}</span>
    <label>Rows<select aria-label={label+' rows per page'} value={info.page_size} disabled={busy} onChange={event=>chooseSize(Number(event.target.value))}>{[20,50,100].map(size=><option key={size} value={size}>{size}</option>)}</select></label>
    <div className="table-pagination-controls">
      <button type="button" aria-label={label+' first page'} title="First page" disabled={busy||first} onClick={()=>choosePage(1)}><ChevronsLeft size={15}/></button>
      <button type="button" aria-label={label+' previous page'} title="Previous page" disabled={busy||first} onClick={()=>choosePage(info.page-1)}><ChevronLeft size={15}/></button>
      <form onSubmit={event=>{event.preventDefault();const page=Number(target);if(Number.isInteger(page)&&page>=1&&page<=info.total_pages)choosePage(page);}}>
        <span>Page</span><input aria-label={label+' page number'} type="number" required min={1} max={info.total_pages} value={target} disabled={busy||info.total===0} onChange={event=>setTarget(event.target.value)}/><span>of {info.total_pages.toLocaleString('en-US')}</span><button type="submit" disabled={busy||info.total===0}>Go</button>
      </form>
      <button type="button" aria-label={label+' next page'} title="Next page" disabled={busy||last} onClick={()=>choosePage(info.page+1)}><ChevronRight size={15}/></button>
      <button type="button" aria-label={label+' last page'} title="Last page" disabled={busy||last} onClick={()=>choosePage(info.total_pages)}><ChevronsRight size={15}/></button>
    </div>
  </nav>;
}
