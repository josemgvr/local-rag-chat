import { useState, useMemo, type FC } from 'react';
import { Check, Copy } from 'lucide-react';
import hljs from 'highlight.js/lib/common';

interface CodeBlockProps {
  language?: string;
  children: string;
}

export const CodeBlock: FC<CodeBlockProps> = ({ language, children }) => {
  const [copied, setCopied] = useState(false);

  const highlightedHtml = useMemo(() => {
    if (language && hljs.getLanguage(language)) {
      return hljs.highlight(children, { language }).value;
    }
    return hljs.highlightAuto(children).value;
  }, [children, language]);

  const handleCopy = () => {
    navigator.clipboard.writeText(children);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="my-3 rounded-md overflow-hidden bg-[#141416] border border-vault-border font-mono text-xs">
      <div className="flex items-center justify-between px-3 py-1.5 bg-[#1A1A1E] text-vault-muted border-b border-vault-border select-none">
        <span className="lowercase">{language || 'code'}</span>
        <button
          onClick={handleCopy}
          className="flex items-center gap-1 hover:text-vault-text transition-colors"
          title="Copiar código"
        >
          {copied ? <Check size={12} className="text-emerald-400" /> : <Copy size={12} />}
          <span>{copied ? 'Copiado' : 'Copiar'}</span>
        </button>
      </div>
      <pre className="p-3 overflow-x-auto text-gray-200 leading-relaxed font-mono">
        <code dangerouslySetInnerHTML={{ __html: highlightedHtml }} />
      </pre>
    </div>
  );
};
