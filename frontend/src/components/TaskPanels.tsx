import { useState } from 'react';
import { Play, Terminal } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, ApiClientError } from '../api/client';
import type {
  ChunkTextResult,
  CostEstimateResult,
  DivergenceReportResult,
  MetaResponse,
  SafeTruncateResult,
  TaskRunResponse,
  TokenCountResult,
} from '../types/api';
import { TraceViewer } from './TraceViewer';

function CliBanner({ taskType, meta }: { taskType: string; meta: MetaResponse | null }) {
  const info = meta?.tasks.find((t) => t.task_type === taskType);
  if (!info) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      <div className="cli-box">
        <span>
          <Terminal size={12} style={{ verticalAlign: 'middle', marginRight: 6 }} />
          {info.cli_command}
        </span>
        <span className="badge" style={{ background: 'rgba(255,255,255,0.08)', borderColor: 'rgba(255,255,255,0.18)', color: '#cbd5e1' }}>
          {info.test_ref}
        </span>
      </div>
    </div>
  );
}

function ErrorBox({ error }: { error: ApiClientError | string | null }) {
  if (!error) return null;
  if (typeof error === 'string') {
    return <div className="alert error">{error}</div>;
  }
  return (
    <div className="alert error">
      <div>
        <div>
          <strong>{error.code}</strong> ({error.category} — {error.retryable ? 'retryable' : 'non-retryable'}):{' '}
          {error.message}
        </div>
        {error.runId && (
          <div style={{ fontSize: 11.5, marginTop: 4 }} className="mono">
            Recorded failed run ID: {error.runId}
          </div>
        )}
      </div>
    </div>
  );
}

export function TokenCountPanel({ meta, onRunComplete }: { meta: MetaResponse | null; onRunComplete: () => void }) {
  const [text, setText] = useState(
    'Tokenisation converts Unicode text into integer subword IDs using BPE vocabularies like o200k_base and cl100k_base.'
  );
  const [encoding, setEncoding] = useState('o200k_base');
  const [compareAll, setCompareAll] = useState(true);
  const [compareProvider, setCompareProvider] = useState(false);
  const [budget, setBudget] = useState(4000);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<ApiClientError | string | null>(null);
  const [response, setResponse] = useState<TaskRunResponse<TokenCountResult> | null>(null);

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.runTokenCount({
        text,
        encoding_name: encoding,
        include_all_encodings: compareAll,
        compare_with_provider: compareProvider,
        max_input_tokens_budget: budget,
      });
      setResponse(res);
      onRunComplete();
    } catch (err) {
      setError(err instanceof ApiClientError ? err : 'Unexpected error calling backend.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Task 1 — Token Counts</h2>
            <p className="card-desc">
              Counts text locally offline using <code className="mono">tiktoken</code> across three named encodings.
              Optional live provider usage comparison requires <code className="mono">OPENAI_API_KEY</code> on the backend only.
            </p>
          </div>
          <span className="badge primary">Offline-first</span>
        </div>

        <div className="form-grid" style={{ marginBottom: 12 }}>
          <div className="field">
            <label>Named Encoding</label>
            <select value={encoding} onChange={(e) => setEncoding(e.target.value)}>
              {(meta?.encodings || [{ name: 'o200k_base' }, { name: 'cl100k_base' }, { name: 'p50k_base' }]).map((enc) => (
                <option key={enc.name} value={enc.name}>
                  {enc.name}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>Pre-call Input Token Budget</label>
            <input type="number" min={1} value={budget} onChange={(e) => setBudget(Number(e.target.value))} />
          </div>
        </div>

        <div className="field">
          <label>Input Text (limit: {meta?.limits.max_input_chars.toLocaleString() || '500,000'} chars; not persisted raw)</label>
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={4} />
        </div>

        <div className="actions-row">
          <div style={{ display: 'flex', gap: 18, flexWrap: 'wrap' }}>
            <label className="checkbox-row">
              <input type="checkbox" checked={compareAll} onChange={(e) => setCompareAll(e.target.checked)} />
              Compare all 3 encodings
            </label>
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={compareProvider}
                onChange={(e) => setCompareProvider(e.target.checked)}
                disabled={!meta?.provider_configured}
              />
              Compare with provider API {!meta?.provider_configured && '(backend key not set)'}
            </label>
          </div>
          <button className="btn btn-primary" onClick={() => void run()} disabled={loading}>
            <Play size={14} /> {loading ? 'Running…' : 'Run Token Count'}
          </button>
        </div>

        <div style={{ marginTop: 14 }}>
          <CliBanner taskType="token_count" meta={meta} />
        </div>
      </div>

      <ErrorBox error={error} />

      {!response && !error && (
        <div className="empty-state">Click “Run Token Count” to execute the backend tokenizer and inspect its trace.</div>
      )}

      {response && (
        <>
          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="card-title">{response.result.measurement_label}</h3>
                <p className="card-desc">
                  Encoding: <code className="mono">{response.result.encoding}</code> · Duration:{' '}
                  <code className="mono">{response.result.duration_ms} ms</code>
                </p>
              </div>
              <span className="badge success">Local Estimate</span>
            </div>

            <div className="grid-4" style={{ marginBottom: 14 }}>
              <div className="kpi">
                <div className="kpi-label">Local Token Count</div>
                <div className="kpi-value">{response.result.token_count.toLocaleString()}</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Characters</div>
                <div className="kpi-value">{response.result.char_count.toLocaleString()}</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">UTF-8 Bytes</div>
                <div className="kpi-value">{response.result.byte_count.toLocaleString()}</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Chars / Token</div>
                <div className="kpi-value">{response.result.chars_per_token ?? '—'}</div>
              </div>
            </div>

            <div className="alert info" style={{ marginBottom: 14 }}>
              <div>
                <strong>Provider Usage Comparison:</strong>{' '}
                {response.result.provider_comparison.executed && response.result.provider_comparison.actual_usage ? (
                  <>
                    Actual provider prompt_tokens:{' '}
                    <code className="mono">{response.result.provider_comparison.actual_usage.prompt_tokens}</code> (delta:{' '}
                    <code className="mono">{response.result.provider_comparison.delta_prompt_tokens}</code>).{' '}
                    {response.result.provider_comparison.note}
                  </>
                ) : (
                  <span>{response.result.provider_comparison.reason} No API usage was fabricated.</span>
                )}
              </div>
            </div>

            {response.result.all_encodings_comparison.length > 0 && (
              <div className="table-wrap" style={{ marginBottom: 14 }}>
                <table>
                  <thead>
                    <tr>
                      <th>Encoding</th>
                      <th>Token Count</th>
                      <th>Chars / Token</th>
                      <th>Tokens / Char</th>
                    </tr>
                  </thead>
                  <tbody>
                    {response.result.all_encodings_comparison.map((row) => (
                      <tr key={row.encoding}>
                        <td className="mono">{row.encoding}</td>
                        <td className="mono">{row.token_count}</td>
                        <td className="mono">{row.chars_per_token ?? '—'}</td>
                        <td className="mono">{row.tokens_per_char}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div className="kpi-label" style={{ marginBottom: 4 }}>
              Token ID Preview {response.result.token_ids_preview_truncated ? '(first 64 shown)' : ''}
            </div>
            <pre className="code-block">{JSON.stringify(response.result.token_ids_preview)}</pre>
          </div>

          <div className="card">
            <h3 className="card-title" style={{ marginBottom: 10 }}>Structured Trace</h3>
            <TraceViewer traces={response.traces} runId={response.run_id} />
          </div>
        </>
      )}
    </div>
  );
}

export function CostEstimatePanel({ meta, onRunComplete }: { meta: MetaResponse | null; onRunComplete: () => void }) {
  const models = Object.values(meta?.pricing.models || {});
  const [model, setModel] = useState('gpt-4o-mini');
  const [inputTokens, setInputTokens] = useState(10000);
  const [outputTokens, setOutputTokens] = useState(2500);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<ApiClientError | string | null>(null);
  const [response, setResponse] = useState<TaskRunResponse<CostEstimateResult> | null>(null);

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.runCostEstimate({
        model,
        input_tokens: inputTokens,
        output_tokens: outputTokens,
      });
      setResponse(res);
      onRunComplete();
    } catch (err) {
      setError(err instanceof ApiClientError ? err : 'Unexpected error calling backend.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Task 2 — Cost Estimate</h2>
            <p className="card-desc">
              Decimal USD calculation from the versioned pricing fixture table (<code className="mono">{meta?.pricing.table_version || 'fixture'}</code>).
              Rejects unknown models and negative/invalid values.
            </p>
          </div>
          <span className="badge warn">Estimate Only (Fixture Rates)</span>
        </div>

        <div className="alert warn" style={{ marginBottom: 14 }}>
          <div>{meta?.pricing.disclaimer || 'Starter prices are assessment fixtures, not live billing quotes.'}</div>
        </div>

        <div className="form-grid">
          <div className="field">
            <label>Model (configured price table)</label>
            <select value={model} onChange={(e) => setModel(e.target.value)}>
              {models.length > 0 ? (
                models.map((m) => (
                  <option key={m.model_id} value={m.model_id}>
                    {m.model_id} — ${m.input_usd_per_1m}/1M in, ${m.output_usd_per_1m}/1M out
                  </option>
                ))
              ) : (
                <option value="gpt-4o-mini">gpt-4o-mini</option>
              )}
            </select>
          </div>
          <div className="field">
            <label>Input Tokens (integer ≥ 0)</label>
            <input type="number" value={inputTokens} onChange={(e) => setInputTokens(Number(e.target.value))} />
          </div>
          <div className="field">
            <label>Output Tokens (integer ≥ 0)</label>
            <input type="number" value={outputTokens} onChange={(e) => setOutputTokens(Number(e.target.value))} />
          </div>
        </div>

        <div className="actions-row">
          <span style={{ fontSize: 12, color: 'var(--text-soft)' }}>
            Tip: try entering a negative number to verify deterministic non-retryable validation errors.
          </span>
          <button className="btn btn-primary" onClick={() => void run()} disabled={loading}>
            <Play size={14} /> {loading ? 'Calculating…' : 'Estimate Cost'}
          </button>
        </div>
        <div style={{ marginTop: 14 }}>
          <CliBanner taskType="cost_estimate" meta={meta} />
        </div>
      </div>

      <ErrorBox error={error} />

      {response && (
        <>
          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="card-title">{response.result.label}</h3>
                <p className="card-desc">
                  Model: <code className="mono">{response.result.model}</code> · Source: {response.result.rates.source}
                </p>
              </div>
              <span className="badge warn">{response.result.rates.price_type}</span>
            </div>
            <div className="grid-3">
              <div className="kpi">
                <div className="kpi-label">Estimated Input USD</div>
                <div className="kpi-value">${response.result.estimated_input_usd.toFixed(6)}</div>
                <div className="kpi-sub">{response.result.input_tokens.toLocaleString()} tokens @ ${response.result.rates.input_usd_per_1m}/1M</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Estimated Output USD</div>
                <div className="kpi-value">${response.result.estimated_output_usd.toFixed(6)}</div>
                <div className="kpi-sub">{response.result.output_tokens.toLocaleString()} tokens @ ${response.result.rates.output_usd_per_1m}/1M</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Estimated Total USD</div>
                <div className="kpi-value" style={{ color: 'var(--primary)' }}>
                  ${response.result.estimated_total_usd.toFixed(6)}
                </div>
                <div className="kpi-sub">Table: {response.result.pricing_table_version}</div>
              </div>
            </div>
          </div>
          <div className="card">
            <h3 className="card-title" style={{ marginBottom: 10 }}>Structured Trace</h3>
            <TraceViewer traces={response.traces} runId={response.run_id} />
          </div>
        </>
      )}
    </div>
  );
}

export function SafeTruncatePanel({ meta, onRunComplete }: { meta: MetaResponse | null; onRunComplete: () => void }) {
  const [text, setText] = useState(
    'Safe truncation encodes text into BPE tokens, slices strictly on token boundaries, and decodes back to valid Unicode 🚀 नमस्ते दुनिया!'
  );
  const [encoding, setEncoding] = useState('o200k_base');
  const [maxTokens, setMaxTokens] = useState(12);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<ApiClientError | string | null>(null);
  const [response, setResponse] = useState<TaskRunResponse<SafeTruncateResult> | null>(null);

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.runSafeTruncate({
        text,
        max_tokens: maxTokens,
        encoding_name: encoding,
      });
      setResponse(res);
      onRunComplete();
    } catch (err) {
      setError(err instanceof ApiClientError ? err : 'Unexpected error calling backend.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Task 3 — Safe Truncation</h2>
            <p className="card-desc">
              Encodes, slices on token boundaries, decodes, and re-encodes to prove output stays within budget with valid Unicode (never cuts UTF-8 bytes).
            </p>
          </div>
          <span className="badge primary">Zero-budget tested</span>
        </div>

        <div className="form-grid" style={{ marginBottom: 12 }}>
          <div className="field">
            <label>Encoding</label>
            <select value={encoding} onChange={(e) => setEncoding(e.target.value)}>
              {(meta?.encodings || [{ name: 'o200k_base' }, { name: 'cl100k_base' }, { name: 'p50k_base' }]).map((enc) => (
                <option key={enc.name} value={enc.name}>{enc.name}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>Max Tokens Budget (0 allowed; negative rejected)</label>
            <input type="number" value={maxTokens} onChange={(e) => setMaxTokens(Number(e.target.value))} />
          </div>
        </div>
        <div className="field">
          <label>Input Text</label>
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={4} />
        </div>
        <div className="actions-row">
          <span style={{ fontSize: 12, color: 'var(--text-soft)' }}>
            Token boundaries are not guaranteed to be word boundaries. Raw truncated text is returned in the response but not stored in DB by default.
          </span>
          <button className="btn btn-primary" onClick={() => void run()} disabled={loading}>
            <Play size={14} /> {loading ? 'Truncating…' : 'Run Safe Truncate'}
          </button>
        </div>
        <div style={{ marginTop: 14 }}>
          <CliBanner taskType="safe_truncate" meta={meta} />
        </div>
      </div>

      <ErrorBox error={error} />

      {response && (
        <>
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">Truncation Validation Result</h3>
              <div style={{ display: 'flex', gap: 6 }}>
                <span className={`badge ${response.result.within_budget ? 'success' : 'danger'}`}>
                  {response.result.within_budget ? 'Within Budget' : 'Over Budget'}
                </span>
                <span className={`badge ${response.result.unicode_valid ? 'success' : 'danger'}`}>
                  {response.result.unicode_valid ? 'Valid Unicode' : 'Invalid Unicode'}
                </span>
              </div>
            </div>
            <div className="grid-4" style={{ marginBottom: 14 }}>
              <div className="kpi">
                <div className="kpi-label">Original Tokens</div>
                <div className="kpi-value">{response.result.original_token_count}</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Output Tokens</div>
                <div className="kpi-value">{response.result.output_token_count}</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Was Truncated</div>
                <div className="kpi-value" style={{ fontSize: 16 }}>{String(response.result.was_truncated)}</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Roundtrip Trims</div>
                <div className="kpi-value">{response.result.roundtrip_adjustment_steps}</div>
              </div>
            </div>
            <div className="kpi-label" style={{ marginBottom: 4 }}>Decoded Output</div>
            <pre className="code-block">{response.result.truncated_text || '(empty string)'}</pre>
          </div>
          <div className="card">
            <h3 className="card-title" style={{ marginBottom: 10 }}>Structured Trace</h3>
            <TraceViewer traces={response.traces} runId={response.run_id} />
          </div>
        </>
      )}
    </div>
  );
}

export function ChunkTextPanel({ meta, onRunComplete }: { meta: MetaResponse | null; onRunComplete: () => void }) {
  const [useFixture, setUseFixture] = useState(true);
  const [customText, setCustomText] = useState('');
  const [encoding, setEncoding] = useState('o200k_base');
  const [chunkSize, setChunkSize] = useState(512);
  const [overlap, setOverlap] = useState(64);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<ApiClientError | string | null>(null);
  const [response, setResponse] = useState<TaskRunResponse<ChunkTextResult> | null>(null);

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.runChunkText({
        use_fixture_50k: useFixture,
        text: useFixture ? undefined : customText,
        encoding_name: encoding,
        chunk_size: chunkSize,
        overlap,
        include_chunk_previews: false,
      });
      setResponse(res);
      onRunComplete();
    } catch (err) {
      setError(err instanceof ApiClientError ? err : 'Unexpected error calling backend.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Task 4 — Overlapping Chunks (50,000-Word Fixture)</h2>
            <p className="card-desc">
              Splits a reproducible synthetic 50,000-word fixture into overlapping token-bounded chunks. Raw fixture text is never stored in the database.
            </p>
          </div>
          <span className="badge primary">No raw fixture persisted</span>
        </div>

        <div className="form-grid" style={{ marginBottom: 12 }}>
          <div className="field">
            <label>Encoding</label>
            <select value={encoding} onChange={(e) => setEncoding(e.target.value)}>
              {(meta?.encodings || [{ name: 'o200k_base' }, { name: 'cl100k_base' }, { name: 'p50k_base' }]).map((enc) => (
                <option key={enc.name} value={enc.name}>{enc.name}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>Chunk Size (tokens, positive)</label>
            <input type="number" value={chunkSize} onChange={(e) => setChunkSize(Number(e.target.value))} />
          </div>
          <div className="field">
            <label>Overlap (tokens, 0 ≤ overlap &lt; size)</label>
            <input type="number" value={overlap} onChange={(e) => setOverlap(Number(e.target.value))} />
          </div>
        </div>

        <label className="checkbox-row" style={{ marginBottom: 10 }}>
          <input type="checkbox" checked={useFixture} onChange={(e) => setUseFixture(e.target.checked)} />
          Use reproducible synthetic 50,000-word fixture (recommended)
        </label>

        {!useFixture && (
          <div className="field">
            <label>Custom Input Text</label>
            <textarea value={customText} onChange={(e) => setCustomText(e.target.value)} rows={4} />
          </div>
        )}

        <div className="actions-row">
          <span style={{ fontSize: 12, color: 'var(--text-soft)' }}>
            Max chunks guardrail: {meta?.limits.max_chunks.toLocaleString() || '2,000'}
          </span>
          <button className="btn btn-primary" onClick={() => void run()} disabled={loading}>
            <Play size={14} /> {loading ? 'Chunking…' : 'Run Chunking Verification'}
          </button>
        </div>
        <div style={{ marginTop: 14 }}>
          <CliBanner taskType="chunk_text" meta={meta} />
        </div>
      </div>

      <ErrorBox error={error} />

      {response && (
        <>
          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="card-title">Chunking Summary — {response.result.source_kind}</h3>
                <p className="card-desc">
                  SHA-256 prefix: <code className="mono">{response.result.source_sha256_prefix}</code> · Step size:{' '}
                  <code className="mono">{response.result.step_size}</code> tokens
                </p>
              </div>
              <span className={`badge ${response.result.all_within_cap ? 'success' : 'danger'}`}>
                {response.result.all_within_cap
                  ? `All ${response.result.chunk_count} chunks ≤ ${response.result.chunk_size}`
                  : 'Cap Violation'}
              </span>
            </div>

            <div className="grid-4" style={{ marginBottom: 16 }}>
              <div className="kpi">
                <div className="kpi-label">Total Words</div>
                <div className="kpi-value">{response.result.total_words.toLocaleString()}</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Total Tokens</div>
                <div className="kpi-value">{response.result.total_tokens.toLocaleString()}</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Chunk Count</div>
                <div className="kpi-value">{response.result.chunk_count}</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Min / Avg / Max</div>
                <div className="kpi-value" style={{ fontSize: 15 }}>
                  {response.result.min_chunk_tokens} / {response.result.avg_chunk_tokens} / {response.result.max_chunk_tokens}
                </div>
              </div>
            </div>

            <div style={{ height: 220, marginBottom: 16 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={response.result.chunks.slice(0, 40)}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="index" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="token_count" name="Chunk Tokens" fill="#0f766e" radius={[3, 3, 0, 0]} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="table-wrap" style={{ maxHeight: 240 }}>
              <table>
                <thead>
                  <tr>
                    <th>Index</th>
                    <th>Token Range</th>
                    <th>Tokens</th>
                    <th>Chars</th>
                    <th>Within Cap</th>
                  </tr>
                </thead>
                <tbody>
                  {response.result.chunks.slice(0, 25).map((c) => (
                    <tr key={c.index}>
                      <td className="mono">{c.index}</td>
                      <td className="mono">
                        [{c.start_token}, {c.end_token})
                      </td>
                      <td className="mono">{c.token_count}</td>
                      <td className="mono">{c.char_count}</td>
                      <td>
                        <span className={`badge ${c.within_cap ? 'success' : 'danger'}`}>
                          {c.within_cap ? 'yes' : 'no'}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="card">
            <h3 className="card-title" style={{ marginBottom: 10 }}>Structured Trace</h3>
            <TraceViewer traces={response.traces} runId={response.run_id} />
          </div>
        </>
      )}
    </div>
  );
}

export function DivergenceReportPanel({ meta, onRunComplete }: { meta: MetaResponse | null; onRunComplete: () => void }) {
  const [encoding, setEncoding] = useState('o200k_base');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<ApiClientError | string | null>(null);
  const [response, setResponse] = useState<TaskRunResponse<DivergenceReportResult> | null>(null);

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.runDivergenceReport({
        encoding_name: encoding,
        compare_all_encodings: true,
      });
      setResponse(res);
      onRunComplete();
    } catch (err) {
      setError(err instanceof ApiClientError ? err : 'Unexpected error calling backend.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Task 5 — Divergence Report (English, Code, Non-Latin)</h2>
            <p className="card-desc">
              Measures reproducible, fully disclosed samples and plots characters vs UTF-8 bytes vs tokens.
            </p>
          </div>
          <span className="badge indigo">Reproducible samples</span>
        </div>

        <div className="actions-row" style={{ marginTop: 4 }}>
          <div className="field" style={{ minWidth: 220 }}>
            <label>Primary Encoding</label>
            <select value={encoding} onChange={(e) => setEncoding(e.target.value)}>
              {(meta?.encodings || [{ name: 'o200k_base' }, { name: 'cl100k_base' }, { name: 'p50k_base' }]).map((enc) => (
                <option key={enc.name} value={enc.name}>{enc.name}</option>
              ))}
            </select>
          </div>
          <button className="btn btn-primary" onClick={() => void run()} disabled={loading}>
            <Play size={14} /> {loading ? 'Measuring…' : 'Generate Divergence Report'}
          </button>
        </div>

        <div style={{ marginTop: 14 }}>
          <CliBanner taskType="divergence_report" meta={meta} />
        </div>
      </div>

      <ErrorBox error={error} />

      {!response && !error && (
        <div className="empty-state">Click “Generate Divergence Report” to measure all three scripts and render the chart.</div>
      )}

      {response && (
        <>
          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="card-title">Characters vs UTF-8 Bytes vs Tokens ({response.result.encoding})</h3>
                <p className="card-desc">{response.result.sample_disclosure}</p>
              </div>
            </div>

            <div className="alert info" style={{ marginBottom: 16 }}>
              <div>{response.result.explanation}</div>
            </div>

            <div style={{ height: 300, marginBottom: 18 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={response.result.chart_series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="label" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="characters" name="Characters" fill="#64748b" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                  <Bar dataKey="utf8_bytes" name="UTF-8 Bytes" fill="#4338ca" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                  <Bar dataKey="tokens" name="Tokens" fill="#0f766e" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="table-wrap" style={{ marginBottom: 16 }}>
              <table>
                <thead>
                  <tr>
                    <th>Sample</th>
                    <th>Script</th>
                    <th>Chars</th>
                    <th>Bytes</th>
                    <th>Tokens</th>
                    <th>Chars / Token</th>
                    <th>Tokens / Char</th>
                  </tr>
                </thead>
                <tbody>
                  {response.result.measurements.map((m) => (
                    <tr key={m.sample_id}>
                      <td style={{ fontWeight: 600 }}>{m.label}</td>
                      <td>{m.script}</td>
                      <td className="mono">{m.char_count}</td>
                      <td className="mono">{m.byte_count}</td>
                      <td className="mono">{m.token_count}</td>
                      <td className="mono">{m.chars_per_token}</td>
                      <td className="mono">{m.tokens_per_char}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="grid-3">
              {response.result.measurements.map((m) => (
                <div key={m.sample_id}>
                  <div className="kpi-label" style={{ marginBottom: 4 }}>
                    Disclosed Sample — {m.label}
                  </div>
                  <pre className="code-block" style={{ maxHeight: 150 }}>{m.sample_text}</pre>
                </div>
              ))}
            </div>
          </div>

          <div className="card">
            <h3 className="card-title" style={{ marginBottom: 10 }}>Cross-Encoding Comparison Matrix</h3>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Encoding</th>
                    <th>Sample</th>
                    <th>Chars</th>
                    <th>Bytes</th>
                    <th>Tokens</th>
                    <th>Chars / Token</th>
                  </tr>
                </thead>
                <tbody>
                  {response.result.encoding_matrix.map((row) => (
                    <tr key={`${row.encoding}-${row.sample_id}`}>
                      <td className="mono">{row.encoding}</td>
                      <td>{row.label}</td>
                      <td className="mono">{row.char_count}</td>
                      <td className="mono">{row.byte_count}</td>
                      <td className="mono">{row.token_count}</td>
                      <td className="mono">{row.chars_per_token}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="card">
            <h3 className="card-title" style={{ marginBottom: 10 }}>Structured Trace</h3>
            <TraceViewer traces={response.traces} runId={response.run_id} />
          </div>
        </>
      )}
    </div>
  );
}
