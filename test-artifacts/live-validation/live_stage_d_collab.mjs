import { chromium } from '../../frontend/node_modules/playwright/index.mjs';
import * as fs from 'fs';
import * as path from 'path';

const BASE_URL = process.env.LIVE_VAL_BASE_URL;
const SCREENSHOT_DIR = process.env.LIVE_VAL_SCREENSHOT_DIR;
const OUT_FILE = process.env.LIVE_VAL_OUT_FILE;

function resolveChromiumExecutable() {
  const localAppData = process.env.LOCALAPPDATA || '';
  const candidates = [
    path.join(localAppData, 'ms-playwright', 'chromium-1223', 'chrome-win64', 'chrome.exe'),
    path.join(localAppData, 'ms-playwright', 'chromium_headless_shell-1223', 'chrome-headless-shell-win64', 'chrome-headless-shell.exe'),
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  ];
  for (const c of candidates) {
    if (c && fs.existsSync(c)) return c;
  }
  return undefined;
}

async function fetchJson(url, opts = {}) {
  const res = await fetch(url, opts);
  const body = await res.json().catch(() => ({}));
  return { status: res.status, body };
}

async function waitAnyCheckpoint(runId, timeoutMs = 180000) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeoutMs) {
    const { status, body } = await fetchJson(`${BASE_URL}/api/workflows/${runId}`);
    if (status === 200) {
      if (body.status === 'failed' || body.status === 'cancelled') {
        throw new Error(`Collaborative run failed: ${body.error_message}`);
      }
      if (body.status === 'completed' || body.status === 'completed_with_warnings' || body.status === 'completed_insufficient_evidence') {
        return { run: body, checkpoint: null, done: true };
      }
      const pending = (body.checkpoints || []).find((c) => c.status === 'pending_approval');
      if (body.status === 'waiting_for_approval' && pending) {
        return { run: body, checkpoint: pending, done: false };
      }
    }
    await new Promise((r) => setTimeout(r, 1000));
  }
  throw new Error('Timed out waiting for Collaborative checkpoint.');
}

async function run() {
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
  const browser = await chromium.launch({
    executablePath: resolveChromiumExecutable(),
    headless: true,
  });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();

  const consoleErrors = [];
  const pageErrors = [];
  const serverErrors = [];
  await page.route(/fonts\.(googleapis|gstatic)\.com/, (route) =>
    route.fulfill({ status: 200, contentType: 'text/css', body: '' })
  );
  page.on('console', (msg) => {
    if (msg.type() === 'error') consoleErrors.push(msg.text());
  });
  page.on('pageerror', (err) => pageErrors.push(err.message));
  page.on('response', (res) => {
    if (res.status() >= 500) serverErrors.push(`${res.status()} ${res.url()}`);
  });

  try {
    await page.goto(`${BASE_URL}/research/new`, { waitUntil: 'networkidle' });
    await page.getByRole('textbox', { name: /Research Topic/i }).fill('Explainable federated learning in clinical medical imaging');
    await page.getByRole('textbox', { name: /Scientific Objective/i }).fill(
      'Evaluate robustness, privacy, and calibration of explainable federated models for medical imaging tasks.'
    );
    await page.getByLabel('Start Year', { exact: true }).fill('2021');
    await page.getByLabel('End Year', { exact: true }).fill('2026');
    await page.getByLabel('Max Provider Queries', { exact: true }).fill('40');
    await page.getByLabel('Max Total Runtime (sec)', { exact: true }).fill('300');

    await page.getByRole('button', { name: /Advanced Criteria, Academic Providers & Citation Style/i }).click();
    await page.getByLabel('Max Candidate Papers', { exact: true }).fill('6');

    // Keep hosted LLM disabled per Instruction #1 (billing confirmation gate)
    const llmChk = page.getByLabel(/Authorize hosted LLM assistance/i);
    if (await llmChk.isChecked()) await llmChk.uncheck();

    // Uncheck Semantic Scholar & Crossref so Collaborative run conserves Stage D's 40 HTTP cap cleanly via OpenAlex + arXiv
    const s2Chk = page.getByLabel('Semantic Scholar', { exact: true });
    if (await s2Chk.isChecked()) await s2Chk.uncheck();
    const crChk = page.getByLabel('Crossref', { exact: true });
    if (await crChk.isChecked()) await crChk.uncheck();

    // Select default Collaborative mode & launch
    await page.getByRole('radio', { name: /Collaborative/i }).click();

    await page.getByRole('button', { name: /Start Research Workflow/i }).click();
    await page.waitForURL(/\/projects\/.+/, { timeout: 20000 });
    const projectId = page.url().split('/projects/')[1].split('/')[0];

    const wfList = await fetchJson(`${BASE_URL}/api/research-requests/${projectId}/workflows`);
    const runId = wfList.body[0].id;

    const checkpointsApproved = [];
    let finalReportResult = null;
    for (let i = 0; i < 10; i++) {
      const st = await waitAnyCheckpoint(runId);
      if (st.done) break;
      const cp = st.checkpoint;
      if (checkpointsApproved.length === 0) {
        await page.reload({ waitUntil: 'networkidle' });
        await page.getByText(/Human Review Gate Paused/i).waitFor({ timeout: 15000 });
        await page.screenshot({ path: path.join(SCREENSHOT_DIR, '08_stage_d_collaborative_paused.png') });
      }
      checkpointsApproved.push(cp.stage_key);
      if (cp.stage_key === 'final_approval_gate') {
        const reps = await fetchJson(`${BASE_URL}/api/research-requests/${projectId}/reports`);
        const curRep = reps.body.find((r) => r.is_current) || reps.body[0];
        const det = await fetchJson(`${BASE_URL}/api/reports/${curRep.id}`);
        const warnings = det.body?.latest_validation?.warnings || [];
        const fin = await fetchJson(`${BASE_URL}/api/workflows/${runId}/reports/${curRep.id}/finalize`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            decision_by: 'stage_d_validator',
            notes: 'Collaborative run final sign-off.',
            expected_report_version: det.body.report_version,
            expected_snapshot_hash: det.body.reviewed_snapshot_hash,
            acknowledged_warnings: warnings,
          }),
        });
        if (fin.status !== 200) throw new Error(`Collaborative finalize failed: ${fin.status} ${JSON.stringify(fin.body)}`);
        finalReportResult = fin.body?.report?.status || det.body.status;
        break;
      }
      const approve = await fetchJson(`${BASE_URL}/api/workflows/${runId}/checkpoints/${cp.id}/approve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ decision_by: 'stage_d_validator', notes: `Approved ${cp.stage_key}` }),
      });
      if (approve.status !== 200) throw new Error(`Approve ${cp.stage_key} failed: ${approve.status}`);
    }

    await page.reload({ waitUntil: 'networkidle' });
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '09_stage_d_collaborative_completed.png') });

    const finalWf = await fetchJson(`${BASE_URL}/api/workflows/${runId}`);
    fs.writeFileSync(
      OUT_FILE,
      JSON.stringify(
        {
          status: 'PASSED',
          projectId,
          runId,
          checkpointsApproved,
          finalWorkflowStatus: finalWf.body.status,
          finalReportStatus: finalReportResult,
          consoleErrors,
          pageErrors,
          serverErrors,
        },
        null,
        2
      )
    );
    if (consoleErrors.length || pageErrors.length || serverErrors.length) {
      throw new Error(`Browser errors detected: console=${consoleErrors.length} page=${pageErrors.length} 5xx=${serverErrors.length}`);
    }
  } finally {
    await browser.close();
  }
}

run().catch((err) => {
  console.error(err);
  process.exit(1);
});
