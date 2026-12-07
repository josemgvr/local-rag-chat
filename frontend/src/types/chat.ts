export interface GenerationMetrics {
  tokensPerSecond: number;
  totalTokens: number;
  durationSeconds: number;
  isCompleted: boolean;
}

export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  createdAt: Date;
  metrics?: GenerationMetrics;
}

export interface HealthStatus {
  status: string;
  vault_path: string;
  llm_model: string;
  embed_model: string;
}

export interface ChatTurn {
  role: 'user' | 'assistant';
  content: string;
}

export interface QueryRequest {
  query: string;
  top_k?: number;
  history?: ChatTurn[];
}
