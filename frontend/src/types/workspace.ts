export type PanelView = 'fetch' | 'files' | 'filters' | 'range' | 'results' | 'chart'
export interface ChatMessage { id: number; role: 'user' | 'assistant'; text: string; attachments?: string[] }
