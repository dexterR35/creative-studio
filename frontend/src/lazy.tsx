import React, { useEffect, useRef, useState } from 'react';

/** Small cached preview for an image asset URL; originals stay untouched. */
export const thumb = (url?: string | null) => url ? url.replace(/\/assets\/([a-f0-9]{32})\/file$/, '/assets/$1/thumb') : '';

/** Renders a long list in pages, adding the next page when the end scrolls into view. */
export function useProgressive<T>(items: T[], page = 24) {
  const [count, setCount] = useState(page);
  const sentinel = useRef<HTMLDivElement>(null);
  const more = count < items.length;
  useEffect(() => {
    const node = sentinel.current;
    if (!node || !more) return;
    const observer = new IntersectionObserver(entries => {
      if (entries.some(e => e.isIntersecting)) setCount(c => c + page);
    }, { rootMargin: '800px 0px' });
    observer.observe(node);
    return () => observer.disconnect();
  }, [more, page, count]);
  const loader = more ? <div ref={sentinel} className="load-more" aria-hidden="true"><span/>Loading more…</div> : null;
  return { visible: items.slice(0, count), loader };
}

/** A grid that renders its items page by page. */
export function ProgressiveGrid<T>({ items, render, className }: { items: T[]; render: (item: T) => React.ReactNode; className: string }) {
  const { visible, loader } = useProgressive(items);
  return <><div className={className}>{visible.map(render)}</div>{loader}</>;
}
