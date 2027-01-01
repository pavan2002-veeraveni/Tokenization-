import { expect, test } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const shotsDir = path.resolve(__dirname, '..', '..', 'evidence', 'verification', 'screenshots');
fs.mkdirSync(shotsDir, { recursive: true });

test.describe('Tokenisation Platform — Real Browser E2E Suite', () => {
  test('Workflows 1-8: complete UI, multilingual, validation, Recharts, history, recovery & responsive checks', async ({ page }) => {
    const unexpectedConsoleErrors: string[] = [];
    page.on('console', (msg) => {
      if (msg.type() === 'error') {
        const text = msg.text();
        // Ignore expected HTTP 422 / 500 error logs triggered intentionally by negative/recovery tests
        if (!text.includes('422') && !text.includes('Failed to load resource') && !text.includes('net::ERR_FAILED')) {
          unexpectedConsoleErrors.push(text);
        }
      }
    });

    // WF-0: Overview & Checklist on desktop (fresh DB starts 6/7 until all 5 tasks succeed)
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto('/');
    await expect(page.getByText('Connected')).toBeVisible();
    await expect(page.getByText('No raw user text persisted')).toBeVisible();
    await expect(page.getByText('6/7')).toBeVisible();
    await page.screenshot({ path: path.join(shotsDir, '01_overview_desktop.png'), fullPage: true });

    // WF-1 & WF-3: Task 1 Multilingual Token Counts (English + Hindi + Telugu + Emoji)
    await page.getByRole('button', { name: /1\. Token Counts/i }).click();
    await page.getByRole('textbox').fill('English हिंदी తెలుగు 🚀');
    await page.getByRole('button', { name: /Run Token Count/i }).click();
    await expect(page.getByText('Local estimate (tiktoken offline BPE count)')).toBeVisible();
    await expect(page.getByRole('cell', { name: 'o200k_base' })).toBeVisible();
    await expect(page.getByRole('cell', { name: 'cl100k_base' })).toBeVisible();
    await expect(page.getByRole('cell', { name: 'p50k_base' })).toBeVisible();
    await page.screenshot({ path: path.join(shotsDir, '02_task1_multilingual.png'), fullPage: true });

    // WF-5: Task 2 Negative validation (input_tokens = -5)
    await page.getByRole('button', { name: /2\. Cost Estimate/i }).click();
    const costInputs = page.getByRole('spinbutton');
    await costInputs.first().fill('-5');
    await page.getByRole('button', { name: /Estimate Cost/i }).click();
    await expect(page.getByText(/negative_token_count/i)).toBeVisible();
    await expect(page.getByText(/Recorded failed run ID:/i)).toBeVisible();
    await page.screenshot({ path: path.join(shotsDir, '03_task2_cost_error.png'), fullPage: true });

    // WF-7: Consecutive valid Task 2 execution recovers cleanly
    await costInputs.first().fill('250000');
    await costInputs.nth(1).fill('50000');
    await page.getByRole('button', { name: /Estimate Cost/i }).click();
    await expect(page.getByText('$0.067500')).toBeVisible();

    // WF-4: Task 3 Safe Truncation (multi-byte emoji + Devanagari)
    await page.getByRole('button', { name: /3\. Safe Truncation/i }).click();
    await page.getByRole('spinbutton').fill('10');
    await page.getByRole('button', { name: /Run Safe Truncate/i }).click();
    await expect(page.getByText('Within Budget', { exact: true })).toBeVisible();
    await expect(page.getByText('Valid Unicode', { exact: true })).toBeVisible();
    await page.screenshot({ path: path.join(shotsDir, '04_task3_safe_truncate.png'), fullPage: true });

    // Task 4: 50,000-word overlapping chunks + real Recharts SVG
    await page.getByRole('button', { name: /4\. Overlapping Chunks/i }).click();
    await page.getByRole('button', { name: /Run Chunking Verification/i }).click();
    await expect(page.getByText(/All 135 chunks ≤ 512/)).toBeVisible();
    await expect(page.locator('.recharts-surface').first()).toBeVisible();
    await page.screenshot({ path: path.join(shotsDir, '05_task4_chunk_50k.png'), fullPage: true });

    // Task 5: Divergence Report + real Recharts grouped bar chart
    await page.getByRole('button', { name: /5\. Divergence Report/i }).click();
    await page.getByRole('button', { name: /Generate Divergence Report/i }).click();
    await expect(page.getByText(/Hindi \(Devanagari\)/i).first()).toBeVisible();
    await expect(page.locator('.recharts-surface').first()).toBeVisible();
    await page.screenshot({ path: path.join(shotsDir, '06_task5_divergence_chart.png'), fullPage: true });

    // Run History & Traces inspection (verify raw truncated_text redacted in DB)
    await page.getByRole('button', { name: /Run History & Traces/i }).click();
    await expect(page.getByText(/Run History & Persisted Evidence/i)).toBeVisible();
    const safeTruncateRow = page.locator('tr', { hasText: 'safe_truncate' }).first();
    await safeTruncateRow.getByRole('button', { name: /Inspect/i }).click();
    await expect(page.getByText(/not persisted by default/i)).toBeVisible();
    await page.screenshot({ path: path.join(shotsDir, '07_run_history_inspect.png'), fullPage: true });

    // WF-6: Controlled outage & recovery simulation
    await page.getByRole('button', { name: /1\. Token Counts/i }).click();
    await page.route('**/api/v1/tasks/token-count', (route) => route.abort('failed'));
    await page.getByRole('button', { name: /Run Token Count/i }).click();
    await expect(page.getByText(/Unexpected error calling backend/i)).toBeVisible();
    await page.unroute('**/api/v1/tasks/token-count');
    await page.getByRole('button', { name: /Run Token Count/i }).click();
    await expect(page.getByText('Local estimate (tiktoken offline BPE count)')).toBeVisible();

    // WF-8: Overview now shows 7/7 + Responsive Tablet & Mobile checks
    await page.getByRole('button', { name: /Overview & Checklist/i }).click();
    await expect(page.getByText('7/7')).toBeVisible();
    await page.setViewportSize({ width: 768, height: 1024 });
    await page.waitForTimeout(200);
    await page.screenshot({ path: path.join(shotsDir, '08_overview_tablet_768.png'), fullPage: true });

    await page.setViewportSize({ width: 390, height: 844 });
    await page.waitForTimeout(200);
    const mobileOverflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
    expect(mobileOverflow).toBe(false);
    await page.screenshot({ path: path.join(shotsDir, '09_overview_mobile_390.png'), fullPage: true });

    expect(unexpectedConsoleErrors).toEqual([]);
  });
});
