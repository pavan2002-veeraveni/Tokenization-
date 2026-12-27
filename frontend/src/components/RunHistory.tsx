import { useEffect, useState } from 'react';
import { Eye, RefreshCw, Trash2 } from 'lucide-react';
import { api, ApiClientError } from '../api/client';
import type { RunDetailResponse, RunSummary } from '../types/api';
import { TraceViewer } from './TraceViewer';

export function RunHistory() {
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [taskFilter, setTaskFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<RunDetailResponse | null>(null);

  const loadRuns = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.listRuns({
        task_type: taskFilter || undefined,
        status: statusFilter || undefined,
        limit: 50,
      });
      setRuns(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Failed to load runs.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadRuns();
  }, [taskFilter, statusFilter]);

  const inspectRun = async (runId: string) => {
    setError(null);
    try {
      const detail = await api.getRun(runId);
      setSelected(detail);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Failed to inspect run.');
    }
  };

  const removeRun = async (runId: string) => {
    try {
      await api.deleteRun(runId);
      if (selected?.run.id === runId) {
        setSelected(null);
      }
      await loadRuns();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Failed to delete run.');
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Run History & Persisted Evidence ({total})</h2>
            <p className="card-desc">
              Sanitized metadata only — API keys, auth headers, and raw user text are excluded by default.
            </p>
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <select
              value={taskFilter}
              onChange={(e) => setTaskFilter(e.target.value)}
              style={{ padding: '7px 10px', borderRadius: 7, border: '1px solid var(--border-strong)' }}
            >
              <option value="">All tasks</option>
              <option value="token_count">token_count</option>
              <option value="cost_estimate">cost_estimate</option>
              <option value="safe_truncate">safe_truncate</option>
              <option value="chunk_text">chunk_text</option>
              <option value="divergence_report">divergence_report</option>
            </select>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              style={{ padding: '7px 10px', borderRadius: 7, border: '1px solid var(--border-strong)' }}
            >
              <option value="">All statuses</option>
              <option value="succeeded">succeeded</option>
              <option value="failed">failed</option>
              <option value="running">running</option>
              <option value="queued">queued</option>
            </select>
            <button className="btn btn-secondary" onClick={() => void loadRuns()} disabled={loading}>
              <RefreshCw size={14} /> Refresh
            </button>
          </div>
        </div>

        {error && <div className="alert error" style={{ marginBottom: 12 }}>{error}</div>}

        {runs.length === 0 ? (
          <div className="empty-state">No matching runs found. Execute any task to populate run history.</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Task</th>
                  <th>Status</th>
                  <th>Encoding</th>
                  <th>Tokens</th>
                  <th>Est. USD</th>
                  <th>Duration</th>
                  <th>Started</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <div style={{ fontWeight: 600 }} className="mono">{r.task_type}</div>
                      <div style={{ fontSize: 11, color: 'var(--text-soft)' }} className="mono">{r.id.slice(0, 8)}…</div>
                    </td>
                    <td>
                      <span
                        className={`badge ${
                          r.status === 'succeeded' ? 'success' : r.status === 'failed' ? 'danger' : 'warn'
                        }`}
                      >
                        {r.status}
                      </span>
                      {r.error_category && (
                        <div style={{ fontSize: 11, color: 'var(--danger)', marginTop: 3 }}>{r.error_category}</div>
                      )}
                    </td>
                    <td className="mono">{r.encoding_name || '—'}</td>
                    <td className="mono">{r.token_count !== null ? r.token_count.toLocaleString() : '—'}</td>
                    <td className="mono">
                      {r.estimated_cost_usd !== null ? `$${r.estimated_cost_usd.toFixed(6)}` : '—'}
                    </td>
                    <td className="mono">{r.duration_ms !== null ? `${r.duration_ms.toFixed(1)} ms` : '—'}</td>
                    <td style={{ fontSize: 11.5 }}>{new Date(r.started_at).toLocaleString()}</td>
                    <td>
                      <div style={{ display: 'flex', gap: 6 }}>
                        <button className="btn btn-secondary" style={{ padding: '5px 9px', fontSize: 12 }} onClick={() => void inspectRun(r.id)}>
                          <Eye size={13} /> Inspect
                        </button>
                        <button className="btn btn-danger" onClick={() => void removeRun(r.id)}>
                          <Trash2 size={13} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {selected && (
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Run Inspection — {selected.run.task_type}</h2>
              <p className="card-desc mono">{selected.run.id}</p>
            </div>
            <span className={`badge ${selected.run.status === 'succeeded' ? 'success' : 'danger'}`}>
              {selected.run.status}
            </span>
          </div>
          {selected.run.error_message && (
            <div className="alert error" style={{ marginBottom: 14 }}>
              <div>
                <strong>{selected.run.error_category}:</strong> {selected.run.error_message}
              </div>
            </div>
          )}
          <div className="grid-2" style={{ marginBottom: 16 }}>
            <div>
              <div className="kpi-label" style={{ marginBottom: 4 }}>Sanitized Input Summary</div>
              <pre className="code-block">{JSON.stringify(selected.run.input_summary, null, 2)}</pre>
            </div>
            <div>
              <div className="kpi-label" style={{ marginBottom: 4 }}>Validated Result JSON</div>
              <pre className="code-block">
                {selected.result_json ? JSON.stringify(selected.result_json, null, 2) : 'No result (failed run)'}
              </pre>
            </div>
          </div>
          <div className="kpi-label" style={{ marginBottom: 8 }}>Structured Trace Events</div>
          <TraceViewer traces={selected.traces} runId={selected.run.id} />
        </div>
      )}
    </div>
  );
}
