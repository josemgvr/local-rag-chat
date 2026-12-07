import React, { useState, useRef, useEffect } from 'react';
import { ArrowUp, Square } from 'lucide-react';

interface ChatInputProps {
  onSend: (message: string) => void;
  onCancel: () => void;
  isStreaming: boolean;
}

export const ChatInput: React.FC<ChatInputProps> = ({ onSend, onCancel, isStreaming }) => {
  const [text, setText] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const handleSubmit = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (isStreaming) {
      onCancel();
      return;
    }
    if (!text.trim()) return;
    onSend(text);
    setText('');
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 180)}px`;
    }
  }, [text]);

  return (
    <form onSubmit={handleSubmit} className="p-4 bg-vault-bg border-t border-vault-border">
      <div className="relative flex items-center bg-vault-panel border border-vault-border rounded-lg focus-within:border-vault-accent transition-colors">
        <textarea
          ref={textareaRef}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={isStreaming ? 'Generando respuesta...' : 'Consulta notas o snippets (Enter para enviar)...'}
          rows={1}
          className="w-full bg-transparent px-3.5 py-3 text-sm text-vault-text placeholder-vault-muted focus:outline-none resize-none max-h-44 font-sans"
        />
        {isStreaming ? (
          <button
            type="button"
            onClick={onCancel}
            className="mr-2.5 p-1.5 rounded bg-rose-500/20 hover:bg-rose-500/30 text-rose-400 border border-rose-500/40 transition-all shrink-0"
            title="Detener generación"
          >
            <Square size={14} fill="currentColor" />
          </button>
        ) : (
          <button
            type="submit"
            disabled={!text.trim()}
            className="mr-2.5 p-1.5 rounded bg-vault-accent hover:bg-vault-accent-hover text-black transition-all disabled:opacity-20 disabled:hover:bg-vault-accent shrink-0"
            title="Enviar mensaje"
          >
            <ArrowUp size={15} strokeWidth={2.5} />
          </button>
        )}
      </div>
    </form>
  );
};
