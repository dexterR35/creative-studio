import { useEffect, useState } from 'react';
import { api } from './api';

export function useImageCapabilities() {
  const [state, setState] = useState({ checked: false, references: false, variations: false });
  useEffect(() => {
    let live = true, checking = false;
    let timer: number | undefined;
    const check = () => {
      if (!live || checking) return;
      checking = true; if (timer !== undefined) window.clearTimeout(timer);
      void api<{reference_images_version?: number; editing_variations_version?: number}>('/health').then(result => {
        if (!live) return;
        const next = { checked: true, references: (result.reference_images_version || 0) >= 1, variations: (result.editing_variations_version || 0) >= 1 };
        setState(next); if (!next.references || !next.variations) timer = window.setTimeout(check, 4000);
      }).catch(() => { if (live) { setState({ checked: true, references: false, variations: false }); timer = window.setTimeout(check, 4000); } }).finally(() => { checking = false; });
    };
    check(); window.addEventListener('focus', check);
    return () => { live = false; if (timer !== undefined) window.clearTimeout(timer); window.removeEventListener('focus', check); };
  }, []);
  return state;
}
