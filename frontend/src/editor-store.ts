import { create } from 'zustand';
import { StudioDocument } from './api';
type Entry = {label: string; document: StudioDocument};
type EditorState = { document: StudioDocument|null; selected: string|null; past: Entry[]; future: Entry[]; label: string; load: (doc: StudioDocument) => void; select: (id: string|null) => void; edit: (label: string, fn: (doc: StudioDocument) => void) => void; undo: () => void; redo: () => void };
export const useEditor = create<EditorState>((set) => ({
  document: null, selected: null, past: [], future: [], label: 'Open document',
  load: document => set({document:{...document,artboards:document.artboards||[]}, selected: document.layers.at(-1)?.id||null, past: [], future: [], label: 'Open document'}),
  select: selected => set({selected}),
  edit: (label, fn) => set(state => {
    if (!state.document) return {};
    const doc = structuredClone(state.document); fn(doc);
    return {document: doc, label, past: [...state.past.slice(-98), {label: state.label, document: state.document}], future: []};
  }),
  undo: () => set(state => {
    const previous = state.past.at(-1); if (!previous || !state.document) return {};
    return {document: previous.document, label: previous.label, past: state.past.slice(0,-1), future: [{label: state.label, document: state.document}, ...state.future]};
  }),
  redo: () => set(state => {
    const next = state.future[0]; if (!next || !state.document) return {};
    return {document: next.document, label: next.label, past: [...state.past, {label: state.label, document: state.document}], future: state.future.slice(1)};
  }),
}));
