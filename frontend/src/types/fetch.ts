export interface FetchDataset { id: string; name: string; description: string; format: string; mode: 'online'|'local'; area: boolean; size: string }
export interface FetchCatalog { datasets: FetchDataset[]; local_sources: Record<string,boolean> }
export interface FetchJob { id: string; status: string; error?:string; datasets: string[]; completed: string[]; failed: string[]; archive?:{status:'running'|'completed'|'failed';message:string}; progress?: { stage?: string; detail?:string; idle_seconds?:number; heartbeat_at?:string; overall_percent?: number } }
export interface ModelStatus { id?:number|null; provider?:string; configured: boolean; base_url: string; model: string; protocol: 'chat'|'responses'; send_reasoning: boolean }
export interface FetchRange { label:string; layer_id?:number; geometry?:import('geojson').Polygon|import('geojson').MultiPolygon; codes?:string[] }
