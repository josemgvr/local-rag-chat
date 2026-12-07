import React, { useState, useEffect } from 'react';
import { RefreshCw, Terminal, CheckCircle2 } from 'lucide-react';
import { checkHealth, triggerVaultSync } from '../services/api';
import type { HealthStatus } from '../types/chat';

export const Header: React.FC = () => {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [syncSuccess, setSyncSuccess] = useState(false);

  useEffect(() => {
    let disposed = false;

    const updateHealth = async () => {
      const data = await checkHealth();
      if (!disposed) setHealth(data);
    };

    const timer = setInterval(updateHealth, 15000);
    const initialPoll = setTimeout(updateHealth, 0);

    return () => {
      disposed = true;
      clearInterval(timer);
      clearTimeout(initialPoll);
    };
  }, []);

  const handleSync = async () => {
    setSyncing(true);
    try {
      await triggerVaultSync();
      setSyncSuccess(true);
      setTimeout(() => setSyncSuccess(false), 2000);
    } catch {
      // Ignorar fallo momentáneo de red
    } finally {
      setSyncing(false);
    }
  };

  return (
    <header className="h-14 border-b border-vault-border bg-vault-panel flex items-center justify-between px-5 select-none shrink-0">
      <div className="flex items-center gap-3">
        <div className="w-7 h-7 rounded-md bg-vault-card border border-vault-border flex items-center justify-center text-vault-accent">
          <Terminal size={15} />
        </div>
        <div className="flex items-baseline gap-2">
          <span className="font-semibold text-sm tracking-tight text-vault-text">Obsidian RAG</span>
          <span className="text-xs text-vault-muted font-mono">{health?.llm_model ?? 'lfm3:1.7b'}</span>
        </div>
      </div>

      <div className="flex items-center gap-4">
        {/* Indicador de Estado */}
        <div className="flex items-center gap-1.5 text-xs font-mono">
          {health ? (
            <span className="flex items-center gap-1.5 text-emerald-400">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
              online
            </span>
          ) : (
            <span className="flex items-center gap-1.5 text-rose-400">
              <span className="w-1.5 h-1.5 rounded-full bg-rose-400"></span>
              offline
            </span>
          )}
        </div>

        {/* Botón Sincronizar Bóveda */}
        <button
          onClick={handleSync}
          disabled={syncing}
          className="flex items-center gap-1.5 text-xs px-2.5 py-1.5 rounded border border-vault-border bg-vault-card hover:bg-vault-border text-vault-text transition-colors disabled:opacity-50"
        >
          {syncSuccess ? (
            <>
              <CheckCircle2 size={13} className="text-emerald-400" />
              <span>Sincronizada</span>
            </>
          ) : (
            <>
              <RefreshCw size={13} className={syncing ? 'animate-spin text-vault-accent' : 'text-vault-muted'} />
              <span>{syncing ? 'Indexando...' : 'Sincronizar'}</span>
            </>
          )}
        </button>
      </div>
    </header>
  );
};
