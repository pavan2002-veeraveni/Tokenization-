import { CheckCircle2, CircleAlert, FileText, RefreshCw, ShieldCheck } from 'lucide-react';
import type { HealthResponse, MetaResponse, SubmissionStatusResponse } from '../types/api';

interface OverviewProps {
  health: HealthResponse | null;
  meta: MetaResponse | null;
  submission: SubmissionStatusResponse | null;
  onRefresh: () => void;
  onNavigate: (tab: string) => void;
}

const TASK_LABELS: Record<string, string> = {
  token_count: 'Task 1 — Token Counts',
  cost_estimate: 'Task 2 — Cost Estimate',
  safe_truncate: 'Task 3 — Safe Truncation',
  chunk_text: 'Task 4 — Overlapping Chunks',
  divergence_report: 'Task 5 — Divergence Report',
};

export function OverviewChecklist({ health, meta, submission, onRefresh, onNavigate }: OverviewProps) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="grid-4">
        <div className="kpi">
          <div className="kpi-label">API Health</div>
          <div className="kpi-value" style={{ fontSize: 16 }}>
            {health?.status === 'ok' ? 'Connected' : 'Offline'}
          </div>
          <div className="kpi-sub">DB dialect: {health?.database.dialect || 'unknown'}</div>
        </div>
        <div className="kpi">
          <div className="kpi-label">Provider Key</div>
          <div className="kpi-value" style={{ fontSize: 16 }}>
            {health?.provider_configured ? 'Configured' : 'Local-Only'}
          </div>
          <div className="kpi-sub">Backend env var only</div>
        </div>
        <div className="kpi">
          <div className="kpi-label">Raw Text Storage</div>
          <div className="kpi-value" style={{ fontSize: 16 }}>
            {health?.persist_raw_text ? 'Enabled' : 'Disabled'}
          </div>
          <div className="kpi-sub">PERSIST_RAW_TEXT default false</div>
        </div>
        <div className="kpi">
          <div className="kpi-label">Submission Checklist</div>
          <div className="kpi-value" style={{ fontSize: 16 }}>
            {submission ? `${submission.completed_items}/${submission.total_items}` : '—'}
          </div>
          <div className="kpi-sub">Live workspace verification</div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Assessment Deliverable Checklist</h2>
            <p className="card-desc">
              Checks backend modules, tests, persisted runs across all 5 tasks, pinned dependencies, traces, migrations, and README.
            </p>
          </div>
          <button className="btn btn-secondary" onClick={onRefresh}>
            <RefreshCw size={14} /> Refresh Status
          </button>
        </div>
        {!submission ? (
          <div className="empty-state">Unable to load submission status from backend API.</div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {submission.checklist.map((item) => (
              <div key={item.id} className="checklist-item">
                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  {item.ok ? (
                    <CheckCircle2 size={17} color="var(--success)" />
                  ) : (
                    <CircleAlert size={17} color="var(--warn)" />
                  )}
                  <div>
                    <div style={{ fontWeight: 600, fontSize: 13 }}>{item.label}</div>
                    <div style={{ fontSize: 12, color: 'var(--text-soft)' }} className="mono">
                      {item.detail}
                    </div>
                  </div>
                </div>
                <span className={`badge ${item.ok ? 'success' : 'warn'}`}>{item.ok ? 'Ready' : 'Pending'}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Task Evidence Matrix</h2>
              <p className="card-desc">Persisted run history recorded by the database for each assessment task.</p>
            </div>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Task</th>
                  <th>Succeeded</th>
                  <th>Failed</th>
                  <th>Latest</th>
                </tr>
              </thead>
              <tbody>
                {(submission?.tasks || []).map((t) => (
                  <tr key={t.task_type}>
                    <td>
                      <button
                        onClick={() => onNavigate(t.task_type)}
                        style={{
                          background: 'none',
                          border: 'none',
                          color: 'var(--primary)',
                          fontWeight: 600,
                          cursor: 'pointer',
                          padding: 0,
                          font: 'inherit',
                        }}
                      >
                        {TASK_LABELS[t.task_type] || t.task_type}
                      </button>
                    </td>
                    <td className="mono">{t.succeeded_runs}</td>
                    <td className="mono">{t.failed_runs}</td>
                    <td>
                      {t.latest_status ? (
                        <span className={`badge ${t.latest_status === 'succeeded' ? 'success' : 'danger'}`}>
                          {t.latest_status}
                        </span>
                      ) : (
                        <span className="badge">None yet</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Guardrails & Active Limits</h2>
              <p className="card-desc">Authoritative bounds enforced by backend configuration.</p>
            </div>
            <ShieldCheck size={18} color="var(--primary)" />
          </div>
          {meta ? (
            <div className="grid-2" style={{ gap: 10 }}>
              <div className="kpi">
                <div className="kpi-label">Max Input Size</div>
                <div className="kpi-value" style={{ fontSize: 15 }}>
                  {meta.limits.max_input_chars.toLocaleString()} chars
                </div>
                <div className="kpi-sub">{meta.limits.max_input_bytes.toLocaleString()} UTF-8 bytes</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Chunk Safety Cap</div>
                <div className="kpi-value" style={{ fontSize: 15 }}>
                  {meta.limits.max_chunks.toLocaleString()} chunks
                </div>
                <div className="kpi-sub">max size {meta.limits.max_chunk_size.toLocaleString()} tokens</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Provider Timeout</div>
                <div className="kpi-value" style={{ fontSize: 15 }}>
                  {meta.limits.provider_timeout_seconds}s
                </div>
                <div className="kpi-sub">max retries: {meta.limits.provider_max_retries}</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Pre-Call Token Budget</div>
                <div className="kpi-value" style={{ fontSize: 15 }}>
                  {meta.limits.provider_max_input_tokens_budget.toLocaleString()}
                </div>
                <div className="kpi-sub">enforced before HTTP call</div>
              </div>
            </div>
          ) : (
            <div className="empty-state">Metadata unavailable.</div>
          )}

          {submission && submission.trace_files.length > 0 && (
            <div style={{ marginTop: 14 }}>
              <div className="kpi-label" style={{ marginBottom: 6 }}>
                Saved Sanitized Trace Artifacts
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                {submission.trace_files.map((f) => (
                  <span key={f} className="badge mono">
                    <FileText size={11} /> {f}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
