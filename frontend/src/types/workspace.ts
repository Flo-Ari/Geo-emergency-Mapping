export type PanelView = 'events' | 'live' | 'disaster' | 'fetch' | 'files' | 'filters' | 'range' | 'results' | 'chart'
export interface ThematicArtifact {id:number;title:string;url:string;thumbnail:string}
export interface ChatMessage { id: number; role: 'user' | 'assistant'; text: string; artifacts?:ThematicArtifact[];attachments?: string[] }
