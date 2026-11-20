export type ResourceType='satellite'|'model'|'line'|'polygon'|'point'|'text'
export type LiveCategory='damage'|'rescue'|'command'
export interface ResourceLocation {name:string;longitude:number|null;latitude:number|null;precision:string}
export interface ExternalResource {id:number;name:string;importer:string;resource_type:ResourceType;origin:string;content:string;category:LiveCategory;location:ResourceLocation;meta:{submission_type?:string;synthetic?:boolean;url?:string;image?:string;provider?:string};layer_id?:number;discovered_at:string;imported_at:string}
export interface ResourcePage {items:ExternalResource[];next:number|null}
export interface NewsPage {items:ExternalResource[];next:string|null;place:ResourceLocation;warning:string;updated_at:string}
export interface DisasterResult {area_m2:number;population:number;population_coverage:number;population_method:string;method:string;threshold:number;synthetic:boolean;screening_only:boolean;pixel_count:number;valid_pixels:number;layer?:import('./spatial').StoredLayer}
