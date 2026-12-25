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

  const milestones = [];
  const t0 = Date.now();
  const mark = (name, detail = {}) => {
    milestones.push({ name, elapsed_s: Number(((Date.now() - t0) / 1000).toFixed(2)), ...detail });
  };

  try {
    // 1. Configure Settings polling interval cleanly (1500ms) for smooth live observation
    await page.goto(`${BASE_URL}/settings`, { waitUntil: 'networkidle' });
    await page.getByLabel(/Live Workflow Polling Cadence/i).selectOption('1500');
    await page.getByRole('button', { name: /Save Browser Preferences/i }).click();
    await page.getByText(/Browser workspace preferences saved/i).waitFor({ timeout: 10000 });

    // 2. Submit real live Autonomous workflow topic
    await page.goto(`${BASE_URL}/research/new`, { waitUntil: 'networkidle' });
    await page.getByRole('textbox', { name: /Research Topic/i }).fill('Explainable AI for federated clinical prediction');
    await page.getByRole('textbox', { name: /Scientific Objective/i }).fill(
      'Investigate limitations in the robustness, calibration and clinical generalizability of explainable federated learning methods for clinical prediction tasks, while identifying and evaluating evidence that existing research may already address candidate gaps.'
    );
    await page.getByLabel('Start Year', { exact: true }).fill('2020');
    await page.getByLabel('End Year', { exact: true }).fill('2026');
    await page.getByLabel('Max Provider Queries', { exact: true }).fill('80');
    await page.getByLabel('Max Total Runtime (sec)', { exact: true }).fill('600');

    // Open Advanced Criteria & set Max Candidate Papers = 15
    await page.getByRole('button', { name: /Advanced Criteria, Academic Providers & Citation Style/i }).click();
    await page.getByLabel('Max Candidate Papers', { exact: true }).fill('15');

    // Fill RQ1 + add RQ2 & RQ3
    await page.getByRole('textbox', { name: 'Research question 1', exact: true }).fill(
      'Which explainability techniques have been evaluated in federated clinical prediction systems?'
    );
    await page.getByRole('button', { name: /Add Question/i }).click();
    await page.getByRole('textbox', { name: 'Research question 2', exact: true }).fill(
      'What evidence exists concerning explanation stability, calibration and generalizability across clinical populations?'
    );
    await page.getByRole('button', { name: /Add Question/i }).click();
    await page.getByRole('textbox', { name: 'Research question 3', exact: true }).fill(
      'Which methodological limitations remain supported after explicit counterevidence retrieval?'
    );

    // Keep hosted LLM unchecked per Mandatory Instruction #2 (billing-free verification paused)
    const llmChk = page.getByLabel(/Authorize hosted LLM assistance/i);
    if (await llmChk.isChecked()) await llmChk.uncheck();

    await page.getByRole('radio', { name: /Autonomous/i }).click();
    await page.getByRole('button', { name: /Start Research Workflow/i }).click();

    await page.waitForURL(/\/projects\/.+/, { timeout: 20000 });
    const projectId = page.url().split('/projects/')[1].split('/')[0];
    mark('workflow_started', { projectId });

    // Confirm drawer stays CLOSED during autonomous background sync (Section 24)
    const drawerVisible = await page.getByRole('dialog', { name: /Autonomous Workflow Activity/i }).isVisible().catch(() => false);
    if (drawerVisible) throw new Error('Activity drawer should remain closed initially.');
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '01_overview_running_drawer_closed.png') });

    // Wait while background stdio MCP stages progress cleanly through Literature -> Evidence -> Gaps -> Report
    await page.getByText(/Awaiting Approval|Completed|Failed|Cancelled/i).first().waitFor({ timeout: 360000 });
    mark('workflow_reached_terminal_or_approval_gate');
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '02_overview_synced_drawer_closed.png') });

    const sectionsNav = page.getByRole('navigation', { name: 'Project sections' });

    // Inspect Literature workspace
    await sectionsNav.getByRole('link', { name: 'Literature' }).click();
    await page.waitForLoadState('networkidle');
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '03_literature_live_corpus.png') });
    mark('literature_viewed');

    // Inspect Evidence workspace
    await sectionsNav.getByRole('link', { name: 'Evidence' }).click();
    await page.waitForLoadState('networkidle');
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '04_evidence_live.png') });
    mark('evidence_viewed');

    // Inspect Research Gaps workspace
    await sectionsNav.getByRole('link', { name: 'Research Gaps' }).click();
    await page.waitForLoadState('networkidle');
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '05_gaps_live.png') });
    mark('gaps_viewed');

    // Inspect Report workspace & Validation tab before opening activity drawer
    await sectionsNav.getByRole('link', { name: 'Report' }).click();
    await page.waitForLoadState('networkidle');
    const valTab = page.getByRole('tab', { name: /Validation & Quality/i });
    if (await valTab.isVisible().catch(() => false)) {
      await valTab.click();
    }
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '06_report_validation_live.png') });
    mark('report_viewed');

    // Open Live Run & Controls drawer to verify MCP stdio traces & budget
    await page.getByRole('button', { name: /Live Run & Controls/i }).click();
    await page.getByRole('tab', { name: /MCP Traces/i }).click();
    await page.getByText(/mcp_stdio/i).first().waitFor({ timeout: 15000 });
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '07_mcp_stdio_traces_drawer.png') });
    mark('mcp_traces_verified_in_ui');

    const result = {
      status: 'PASSED',
      projectId,
      milestones,
      consoleErrors,
      pageErrors,
      serverErrors,
    };
    fs.writeFileSync(OUT_FILE, JSON.stringify(result, null, 2));
    if (consoleErrors.length || pageErrors.length || serverErrors.length) {
      throw new Error(`Runtime UI errors detected: console=${consoleErrors.length}, page=${pageErrors.length}, 5xx=${serverErrors.length}`);
    }
  } finally {
    await browser.close();
  }
}

run().catch((err) => {
  console.error(err);
  process.exit(1);
});
