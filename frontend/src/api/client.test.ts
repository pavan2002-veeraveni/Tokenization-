import { describe, expect, it, vi } from 'vitest';
import { api, ApiClientError } from './client';

function mockFetch(status: number, body: unknown, isJson = true) {
  return vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce({
    ok: status >= 200 && status < 300,
    status,
    json: isJson ? async () => body : async () => { throw new Error('bad json'); },
  } as Response);
}

describe('api client', () => {
  it('calls health, meta, submissionStatus, listRuns with filters, getRun, and deleteRun', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ status: 'ok' }),
    }) as Response);

    await api.health();
    await api.meta();
    await api.submissionStatus();
    await api.listRuns({ task_type: 'token_count', status: 'succeeded', limit: 10 });
    await api.getRun('run/1');
    await api.deleteRun('run/1');

    expect(fetchSpy).toHaveBeenCalledWith(expect.stringContaining('/api/v1/health'), expect.any(Object));
    expect(fetchSpy).toHaveBeenCalledWith(expect.stringContaining('/api/v1/runs?task_type=token_count&status=succeeded&limit=10'), expect.any(Object));
    expect(fetchSpy).toHaveBeenCalledWith(expect.stringContaining('/api/v1/runs/run%2F1'), expect.objectContaining({ method: 'DELETE' }));
  });

  it('posts task payloads to the expected endpoints', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ run_id: 'r1', status: 'succeeded', result: {}, traces: [] }),
    }) as Response);

    await api.runTokenCount({ text: 'hi', encoding_name: 'o200k_base', include_all_encodings: true, compare_with_provider: false });
    await api.runCostEstimate({ model: 'gpt-4o-mini', input_tokens: 10, output_tokens: 5 });
    await api.runSafeTruncate({ text: 'hi', max_tokens: 2, encoding_name: 'o200k_base' });
    await api.runChunkText({ use_fixture_50k: true, encoding_name: 'o200k_base', chunk_size: 512, overlap: 64, include_chunk_previews: false });
    await api.runDivergenceReport({ encoding_name: 'o200k_base', compare_all_encodings: true });

    expect(fetchSpy).toHaveBeenCalledTimes(5);
  });

  it('parses structured backend error envelopes into ApiClientError', async () => {
    mockFetch(422, {
      error: {
        code: 'unknown_model',
        category: 'validation',
        message: 'Unknown model foo',
        retryable: false,
        details: { model: 'foo' },
      },
      run_id: 'run-err-1',
    });

    await expect(api.health()).rejects.toMatchObject({
      name: 'ApiClientError',
      status: 422,
      code: 'unknown_model',
      category: 'validation',
      retryable: false,
      runId: 'run-err-1',
      message: 'Unknown model foo',
    });
  });

  it('falls back to http_<status> when error body is not JSON', async () => {
    mockFetch(502, null, false);
    try {
      await api.health();
      expect.unreachable('should have thrown');
    } catch (err) {
      expect(err).toBeInstanceOf(ApiClientError);
      expect((err as ApiClientError).code).toBe('http_502');
      expect((err as ApiClientError).status).toBe(502);
    }
  });

  it('propagates network failures cleanly', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValueOnce(new TypeError('Failed to fetch'));
    await expect(api.health()).rejects.toThrow('Failed to fetch');
  });
});
