import type { ChatTurn, HealthStatus } from '../types/chat';

const API_BASE_URL = 'http://127.0.0.1:8000';

export async function checkHealth(): Promise<HealthStatus | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/health`, { signal: AbortSignal.timeout(3000) });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

export async function triggerVaultSync(): Promise<{ status: string; message: string }> {
  const res = await fetch(`${API_BASE_URL}/vault/sync`, { method: 'POST' });
  if (!res.ok) throw new Error('No se pudo sincronizar la bóveda');
  return await res.json();
}

export async function streamChat(
  query: string,
  history: ChatTurn[],
  onChunk: (chunk: string) => void,
  signal?: AbortSignal,
  topK = 3
): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, top_k: topK, history }),
    signal,
  });

  if (!response.ok || !response.body) {
    throw new Error(`Error en el servidor: HTTP ${response.status}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder('utf-8');

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      onChunk(decoder.decode(value, { stream: true }));
    }
    // Vaciar los bytes pendientes de un carácter multibyte partido entre chunks.
    const tail = decoder.decode();
    if (tail) onChunk(tail);
  } finally {
    reader.releaseLock();
  }
}
