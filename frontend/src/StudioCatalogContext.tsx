import { createContext, useContext } from 'react';
import type { PlannedModel } from './studio-catalog';
import type { FeatureGroup, StudioFeature } from './studio-features';

export const StudioCatalogContext=createContext<{
 openModel:(model:PlannedModel,group?:FeatureGroup)=>void;
 openTool:(feature:StudioFeature)=>void;
}|null>(null);
export const useStudioCatalog=()=>useContext(StudioCatalogContext);
