import { type FC } from 'react';
import ReactMarkdown from 'react-markdown';
import { Zap } from 'lucide-react';
import type { Message } from '../types/chat';
import { CodeBlock } from './CodeBlock';

interface ChatMessageProps {
  message: Message;
}

export const ChatMessage: FC<ChatMessageProps> = ({ message }) => {
  const isUser = message.role === 'user';
  const metrics = message.metrics;

  return (
    <div className={`px-4 py-4 flex gap-3 ${isUser ? 'bg-transparent' : 'bg-vault-panel/40 border-y border-vault-border/30'}`}>
      <div className="w-5 text-xs font-mono font-bold shrink-0 pt-0.5 select-none text-vault-muted">
        {isUser ? '>' : 'λ'}
      </div>

      <div className="flex-1 overflow-hidden space-y-1">
        <div className="flex items-center justify-between text-xs font-medium text-vault-muted select-none">
          <span>{isUser ? 'Consulta' : 'Bóveda'}</span>

          {/* Métrica de Tokens por Segundo para el Asistente */}
          {!isUser && metrics && metrics.totalTokens > 0 && (
            <div className="flex items-center gap-1.5 font-mono text-[11px] text-vault-muted bg-vault-card/60 px-2 py-0.5 rounded border border-vault-border/40">
              <Zap size={11} className={metrics.isCompleted ? 'text-amber-400' : 'text-amber-400 animate-pulse'} />
              <span className="text-vault-text font-semibold">{metrics.tokensPerSecond} tok/s</span>
              <span>·</span>
              <span>{metrics.durationSeconds}s</span>
              {metrics.isCompleted && (
                <>
                  <span>·</span>
                  <span>{metrics.totalTokens} tokens</span>
                </>
              )}
            </div>
          )}
        </div>

        <div className="text-sm leading-relaxed text-vault-text">
          <ReactMarkdown
            components={{
              pre: ({ children }) => <>{children}</>,
              h1: ({ children }) => (
                <h1 className="mt-5 mb-2 text-lg font-semibold tracking-tight text-vault-text first:mt-0">
                  {children}
                </h1>
              ),
              h2: ({ children }) => (
                <h2 className="mt-4 mb-2 text-base font-semibold tracking-tight text-vault-text">
                  {children}
                </h2>
              ),
              h3: ({ children }) => (
                <h3 className="mt-3 mb-1.5 text-sm font-semibold text-vault-text">{children}</h3>
              ),
              p: ({ children }) => <p className="my-2 leading-relaxed">{children}</p>,
              ul: ({ children }) => (
                <ul className="my-2 list-disc space-y-1 pl-5 marker:text-vault-muted">{children}</ul>
              ),
              ol: ({ children }) => (
                <ol className="my-2 list-decimal space-y-1 pl-5 marker:text-vault-muted">{children}</ol>
              ),
              li: ({ children }) => <li className="pl-0.5">{children}</li>,
              blockquote: ({ children }) => (
                <blockquote className="my-3 border-l-2 border-vault-accent/60 pl-3 text-vault-muted italic">
                  {children}
                </blockquote>
              ),
              a: ({ href, children }) => (
                <a
                  href={href}
                  target="_blank"
                  rel="noreferrer"
                  className="text-vault-accent underline decoration-vault-accent/40 underline-offset-2 hover:decoration-vault-accent"
                >
                  {children}
                </a>
              ),
              hr: () => <hr className="my-4 border-vault-border" />,
              table: ({ children }) => (
                <div className="my-3 overflow-x-auto rounded border border-vault-border">
                  <table className="w-full border-collapse text-xs">{children}</table>
                </div>
              ),
              th: ({ children }) => (
                <th className="border-b border-vault-border bg-vault-card px-2.5 py-1.5 text-left font-semibold text-vault-text">
                  {children}
                </th>
              ),
              td: ({ children }) => (
                <td className="border-b border-vault-border/60 px-2.5 py-1.5 text-vault-muted last:border-b-0">
                  {children}
                </td>
              ),
              code({ className, children }) {
                const match = /language-(\w+)/.exec(className || '');
                const codeString = String(children).replace(/\n$/, '');
                const isBlock = match || codeString.includes('\n');

                if (isBlock) {
                  return <CodeBlock language={match ? match[1] : undefined}>{codeString}</CodeBlock>;
                }

                return (
                  <code className="bg-vault-card border border-vault-border px-1.5 py-0.5 rounded text-xs font-mono text-amber-300">
                    {children}
                  </code>
                );
              },
            }}
          >
            {message.content}
          </ReactMarkdown>
        </div>
      </div>
    </div>
  );
};
