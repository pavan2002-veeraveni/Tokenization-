import { useCallback, useEffect, useState } from 'react';
import {
  BarChart3,
  Calculator,
  ClipboardCheck,
  Hash,
  History,
  Layers,
  Scissors,
} from 'lucide-react';
import { api } from './api/client';
import { OverviewChecklist } from './components/OverviewChecklist';
import { RunHistory } from './components/RunHistory';
import {
  ChunkTextPanel,
  CostEstimatePanel,
  DivergenceReportPanel,
  SafeTruncatePanel,
  TokenCountPanel,
} from './components/TaskPanels';
import type { HealthResponse, MetaResponse, SubmissionStatusResponse } from './types/api';

type TabKey =
  | 'overview'
  | 'token_count'
  | 'cost_estimate'
  | 'safe_truncate'
  | 'chunk_text'
  | 'divergence_report'
  | 'history';

const NAV_ITEMS: Array<{ key: TabKey; label: string; icon: typeof Hash }> = [
  { key: 'overview', label: 'Overview & Checklist', icon: ClipboardCheck },
  { key: 'token_count', label: '1. Token Counts', icon: Hash },
  { key: 'cost_estimate', label: '2. Cost Estimate', icon: Calculator },
  { key: 'safe_truncate', label: '3. Safe Truncation', icon: Scissors },
  { key: 'chunk_text', label: '4. Overlapping Chunks', icon: Layers },
  { key: 'divergence_report', label: '5. Divergence Report', icon: BarChart3 },
  { key: 'history', label: 'Run History & Traces', icon: History },
];

export function App() {
  const [activeTab, setActiveTab] = useState<TabKey>('overview');
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [meta, setMeta] = useState<MetaResponse | null>(null);
  const [submission, setSubmission] = useState<SubmissionStatusResponse | null>(null);

  const refreshSystem = useCallback(async () => {
    try {
      const [h, m, s] = await Promise.all([api.health(), api.meta(), api.submissionStatus()]);
      setHealth(h);
      setMeta(m);
      setSubmission(s);
    } catch {
      setHealth(null);
    }
  }, []);

  useEffect(() => {
    void refreshSystem();
  }, [refreshSystem]);

  const currentLabel = NAV_ITEMS.find((n) => n.key === activeTab)?.label || 'Assessment Dashboard';

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-eyebrow">Topic 1 Assessment</div>
          <div className="brand-title">Tokenisation Platform</div>
          <div className="brand-sub">Implement Tokens in Code</div>
        </div>

        <div>
          <div className="nav-group-label">Assessment Workbench</div>
          <div className="nav-list">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.key}
                  className={`nav-item ${activeTab === item.key ? 'active' : ''}`}
                  onClick={() => setActiveTab(item.key)}
                >
                  <Icon size={16} />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        <div className="sidebar-footer">
          <div>
            <span className={`status-dot ${health?.status === 'ok' ? 'ok' : 'bad'}`} />
            API: {health?.status === 'ok' ? `v${health.version}` : 'unreachable'}
          </div>
          <div>DB: {health?.database.dialect || '—'}</div>
          <div>Mode: {health?.provider_configured ? 'Provider enabled' : 'Offline local-only'}</div>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <h1>{currentLabel}</h1>
          <div className="topbar-meta">
            <span className="badge mono">{api.baseUrl}</span>
            <span className={`badge ${health?.persist_raw_text ? 'warn' : 'success'}`}>
              {health?.persist_raw_text ? 'Raw text persisted' : 'No raw user text persisted'}
            </span>
          </div>
        </header>

        <main className="content">
          {activeTab === 'overview' && (
            <OverviewChecklist
              health={health}
              meta={meta}
              submission={submission}
              onRefresh={() => void refreshSystem()}
              onNavigate={(tab) => setActiveTab(tab as TabKey)}
            />
          )}
          {activeTab === 'token_count' && (
            <TokenCountPanel meta={meta} onRunComplete={() => void refreshSystem()} />
          )}
          {activeTab === 'cost_estimate' && (
            <CostEstimatePanel meta={meta} onRunComplete={() => void refreshSystem()} />
          )}
          {activeTab === 'safe_truncate' && (
            <SafeTruncatePanel meta={meta} onRunComplete={() => void refreshSystem()} />
          )}
          {activeTab === 'chunk_text' && (
            <ChunkTextPanel meta={meta} onRunComplete={() => void refreshSystem()} />
          )}
          {activeTab === 'divergence_report' && (
            <DivergenceReportPanel meta={meta} onRunComplete={() => void refreshSystem()} />
          )}
          {activeTab === 'history' && <RunHistory />}
        </main>
      </div>
    </div>
  );
}

export default App;
