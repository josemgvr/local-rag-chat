import { useState, useCallback, useRef } from 'react';
import type { ChatTurn, Message, GenerationMetrics } from '../types/chat';
import { streamChat } from '../services/api';

const METRICS_TAG = '\n\n__METRICS__:';
const MAX_HISTORY_MESSAGES = 40;

const WELCOME_MESSAGE: Message = {
  id: 'welcome',
  role: 'assistant',
  content:
    'Conectado a tu **Bóveda de Obsidian**. Pregunta sobre cualquier apunte técnico, función o configuración.',
  createdAt: new Date(),
};

interface ParsedChunk {
  text: string;
  rawMetrics?: string;
}

/**
 * Separa el texto visible de la telemetría que envía el backend al final del stream.
 * Mientras el marcador llega troceado se retiene el posible prefijo para que no
 * parpadee en la respuesta. Con `allowPartial = false` solo se corta el marcador real.
 */
function splitMetrics(raw: string, allowPartial = true): ParsedChunk {
  const index = raw.indexOf(METRICS_TAG);
  if (index !== -1) {
    return { text: raw.slice(0, index), rawMetrics: raw.slice(index + METRICS_TAG.length) };
  }

  if (!allowPartial) {
    return { text: raw };
  }

  for (let size = METRICS_TAG.length - 1; size > 1; size -= 1) {
    if (raw.endsWith(METRICS_TAG.slice(0, size))) {
      return { text: raw.slice(0, raw.length - size) };
    }
  }

  return { text: raw };
}

export function useChatStream() {
  const [messages, setMessages] = useState<Message[]>([WELCOME_MESSAGE]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  const cancelStream = useCallback(() => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
      setIsStreaming(false);
    }
  }, []);

  const sendMessage = useCallback(
    async (query: string) => {
      if (!query.trim() || isStreaming) return;

      // Turnos previos para que el backend mantenga el hilo (él los recorta por tokens).
      const history: ChatTurn[] = messages
        .filter((msg) => msg.id !== 'welcome' && msg.content.trim().length > 0)
        .slice(-MAX_HISTORY_MESSAGES)
        .map((msg) => ({ role: msg.role, content: msg.content }));

      const userMessageId = `user-${Date.now()}`;
      const assistantMessageId = `assistant-${Date.now()}`;

      const userMessage: Message = {
        id: userMessageId,
        role: 'user',
        content: query.trim(),
        createdAt: new Date(),
      };

      const initialAssistantMessage: Message = {
        id: assistantMessageId,
        role: 'assistant',
        content: '',
        createdAt: new Date(),
        metrics: {
          tokensPerSecond: 0,
          totalTokens: 0,
          durationSeconds: 0,
          isCompleted: false,
        },
      };

      setMessages((prev) => [...prev, userMessage, initialAssistantMessage]);
      setIsStreaming(true);
      setError(null);

      const controller = new AbortController();
      abortControllerRef.current = controller;

      let startTime = 0;
      let elapsedSeconds = 0;
      let localTokenCount = 0;
      let accumulated = '';
      let nativeMetrics: GenerationMetrics | null = null;

      const patchAssistant = (patch: Partial<Message>) => {
        setMessages((prev) =>
          prev.map((msg) => (msg.id === assistantMessageId ? { ...msg, ...patch } : msg))
        );
      };

      try {
        await streamChat(
          query,
          history,
          (chunk) => {
            if (!startTime) {
              startTime = performance.now();
            }

            accumulated += chunk;
            elapsedSeconds = Math.max((performance.now() - startTime) / 1000, 0.05);

            const { text, rawMetrics } = splitMetrics(accumulated);

            if (rawMetrics !== undefined) {
              try {
                const parsed = JSON.parse(rawMetrics);
                nativeMetrics = {
                  tokensPerSecond: parsed.tps,
                  totalTokens: parsed.tokens,
                  durationSeconds: parsed.duration,
                  isCompleted: true,
                };
                patchAssistant({ content: text, metrics: nativeMetrics });
                return;
              } catch {
                // JSON aún incompleto: seguir mostrando el texto limpio mientras llega el resto.
              }
            }

            if (rawMetrics === undefined) {
              localTokenCount += 1;
            }

            const liveTps = Math.round((localTokenCount / elapsedSeconds) * 10) / 10;

            patchAssistant({
              content: text,
              metrics: {
                tokensPerSecond: liveTps,
                totalTokens: localTokenCount,
                durationSeconds: Math.round(elapsedSeconds * 10) / 10,
                isCompleted: false,
              },
            });
          },
          controller.signal
        );

        // El stream terminó sin bloque de telemetría (p. ej. el backend devolvió un error):
        // cerramos la métrica con la estimación local para que deje de parpadear.
        if (!nativeMetrics) {
          const elapsed = Math.max((performance.now() - startTime) / 1000, 0.1);
          const finalTps = Math.round((localTokenCount / elapsed) * 10) / 10;
          patchAssistant({
            content: splitMetrics(accumulated, false).text,
            metrics: {
              tokensPerSecond: finalTps,
              totalTokens: localTokenCount,
              durationSeconds: Math.round(elapsed * 10) / 10,
              isCompleted: true,
            },
          });
        }
      } catch (err: any) {
        if (err?.name === 'AbortError') {
          // Cancelación intencional: conservamos el texto recibido y cerramos la métrica.
          const elapsed = Math.max((performance.now() - startTime) / 1000, 0.1);
          patchAssistant({
            content: splitMetrics(accumulated, false).text,
            metrics: {
              tokensPerSecond: Math.round((localTokenCount / elapsed) * 10) / 10,
              totalTokens: localTokenCount,
              durationSeconds: Math.round(elapsed * 10) / 10,
              isCompleted: true,
            },
          });
          return;
        }

        setError(err?.message || 'Error de conexión.');
        setMessages((prev) =>
          prev.map((msg) =>
            msg.id === assistantMessageId
              ? {
                  ...msg,
                  content: `${splitMetrics(accumulated, false).text}\n\n*(Conexión interrumpida con Ollama/FastAPI)*`,
                  metrics: msg.metrics ? { ...msg.metrics, isCompleted: true } : undefined,
                }
              : msg
          )
        );
      } finally {
        setIsStreaming(false);
        abortControllerRef.current = null;
      }
    },
    [isStreaming, messages]
  );

  return { messages, isStreaming, error, sendMessage, cancelStream };
}
