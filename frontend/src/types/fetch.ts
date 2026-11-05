export interface FetchDataset { id: string; name: string; description: string; format: string; mode: 'online'|'local'; area: boolean; size: string }
export interface FetchCatalog { datasets: FetchDataset[]; local_sources: Record<string,boolean> }
export interface FetchJob { id: string; status: string; datasets: string[]; completed: string[]; failed: string[]; archive?:{status:'running'|'completed'|'failed';message:string}; progress?: { stage?: string; overall_percent?: number } }
export interface ModelStatus { configured: boolean; base_url: string; model: string; protocol: 'chat'|'responses'; send_reasoning: boolean }
export interface FetchRange { label:string; layer_id?:number; geometry?:import('geojson').Polygon|import('geojson').MultiPolygon; codes?:string[] }
