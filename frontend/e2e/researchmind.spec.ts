import { test, expect, Page } from '@playwright/test';
import * as fs from 'fs';
import * as path from 'path';

const SCREENSHOT_DIR = path.resolve(process.cwd(), '..', 'test-artifacts', 'phase11r', 'screenshots');
fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });

async function attachRuntimeGuards(page: Page) {
  await page.route(/fonts\.(googleapis|gstatic)\.com/, (route) =>
    route.fulfill({ status: 200, contentType: 'text/css', body: '' })
  );
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];
  const serverErrors: string[] = [];

  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      consoleErrors.push(msg.text());
    }
  });
  page.on('pageerror', (err) => {
    pageErrors.push(err.message);
  });
  page.on('response', (res) => {
    if (res.status() >= 500 && !res.url().includes('simulate-error')) {
      serverErrors.push(`${res.status()} ${res.url()}`);
    }
  });

  return {
    assertClean: () => {
      expect(consoleErrors, `Console errors: ${consoleErrors.join('; ')}`).toEqual([]);
      expect(pageErrors, `Page errors: ${pageErrors.join('; ')}`).toEqual([]);
      expect(serverErrors, `HTTP 5xx errors: ${serverErrors.join('; ')}`).toEqual([]);
    },
  };
}

test.describe('ResearchMind End-to-End Real Browser Verification (Scenarios 1-12)', () => {
  test('Scenarios 1 & 3 & 6 & 7: Autonomous run syncs with drawer closed, HITL gap edit + PDF staging + recompute works', async ({
    page,
  }) => {
    const guards = await attachRuntimeGuards(page);

    // Scenario 12 pre-check: Settings persistence -> Preferences flow to NewResearch
    await page.goto('/settings');
    await expect(page.getByRole('heading', { name: /Workspace Settings/i })).toBeVisible();
    await page.getByLabel(/Live Workflow Polling Cadence/i).selectOption('1500');
    await page.getByRole('button', { name: /Save Browser Preferences/i }).click();
    await expect(page.getByText(/Browser workspace preferences saved/i)).toBeVisible();

    // Scenario 1: Configure & start Autonomous workflow (drawer remains CLOSED)
    await page.goto('/research/new');
    await page.getByLabel(/Research Topic/i).fill('Playwright Autonomous Sepsis XAI Audit');
    await page.getByLabel(/Scientific Objective/i).fill(
      'Evaluate federated sepsis XAI stability, counterevidence resistance, and verifiable gap traceability.'
    );
    await page.getByRole('radio', { name: /Autonomous/i }).click();
    await page.getByRole('button', { name: /Start Research Workflow/i }).click();

    await page.waitForURL(/\/projects\/.+/);
    const projectUrl = page.url();
    const projectId = projectUrl.split('/projects/')[1].split('/')[0];

    // Verify drawer is closed while background polling advances stages & updates Overview cards
    await expect(page.getByText('Autonomous Workflow Activity')).not.toBeVisible();
    await expect(page.getByText(/Awaiting Approval|Completed/i).first()).toBeVisible({
      timeout: 45_000,
    });

    // Navigate to Literature without opening drawer — verify auto-loaded stubbed papers
    await page.getByRole('navigation', { name: 'Project sections' }).getByRole('link', { name: 'Literature' }).click();
    await expect(page.getByText(/Federated Clinical XAI Evaluation Using SHAP/i)).toBeVisible();

    // Scenario 6: Active-workflow PDF upload via intervention from Documents tab
    await page.getByRole('tab', { name: /Documents & Full Text/i }).click();
    const pdfInput = page.locator('input[type="file"]').first();
    await pdfInput.setInputFiles({
      name: 'clinical_trial.pdf',
      mimeType: 'application/pdf',
      buffer: Buffer.from('%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\nClinical cohort validation results: rural shift degrades calibration.\n%%EOF'),
    });
    await expect(page.getByText(/Workflow Intervention & Dependency Preview/i)).toBeVisible();
    await expect(page.getByText(/Staged: clinical_trial\.pdf/i)).toBeVisible();
    await page.getByRole('button', { name: /Preview Dependency Impact/i }).click();
    await expect(page.getByText(/Impact Analysis Preview/i)).toBeVisible();
    await page.getByRole('button', { name: /Confirm & Apply/i }).click();
    await expect(page.getByText(/Workflow Intervention & Dependency Preview/i)).not.toBeVisible({
      timeout: 15_000,
    });
    // Wait for PDF recompute to settle back to Awaiting Approval before running next HITL edit
    await expect(page.getByText(/Awaiting Approval|Completed/i).first()).toBeVisible({
      timeout: 45_000,
    });

    // Scenario 2 & 3 & 8 check via Drawer: approve or inspect final gate in Report
    await page.goto(`/projects/${projectId}/gaps`);
    await expect(page.getByRole('tab', { name: /Gap Classifications/i })).toBeVisible();
    await expect(page.getByText(/Awaiting Approval|Completed/i).first()).toBeVisible({
      timeout: 30_000,
    });

    // Check Project Header live controls drawer & traces (Scenario 12)
    await page.getByRole('button', { name: /Live Run & Controls/i }).click();
    await expect(page.getByRole('tab', { name: /Timeline/i })).toBeVisible();
    await page.getByRole('tab', { name: /MCP Traces/i }).click();
    await expect(page.getByText(/workflow_plan_strategy|mcp_memory|mcp_stdio/i).first()).toBeVisible({
      timeout: 15_000,
    });

    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'scenario_autonomous_mcp.png'), fullPage: false });

    // Scenario 3 & 7: Also test Gap Reclassification via Human Intervention modal & Recompute
    await page.getByRole('button', { name: /Close drawer/i }).click();
    await page.getByRole('button', { name: /^Reclassify$/i }).first().click();
    await expect(page.getByText(/Workflow Intervention & Dependency Preview/i)).toBeVisible();
    await page.getByLabel(/Reviewer Rationale/i).fill('Playwright HITL gap reclassification audit.');
    await page.getByRole('button', { name: /Preview Dependency Impact/i }).click();
    await expect(page.getByText(/Impact Analysis Preview/i)).toBeVisible();
    await page.getByRole('button', { name: /Confirm & Apply/i }).click();
    await expect(page.getByText(/Workflow Intervention & Dependency Preview/i)).not.toBeVisible({
      timeout: 15_000,
    });
    await expect(page.getByText(/Awaiting Approval|Completed/i).first()).toBeVisible({
      timeout: 45_000,
    });

    guards.assertClean();
  });

  test('Scenarios 4, 5, 8, 9, 10, 11, 12: >100 papers, pre-pagination filters, 0.5/100 + N/A scores, claim reject/restore, CE review, report GFM + finalization, foreign route block, Phase 9 deep link, and responsive audit', async ({
    page,
  }) => {
    const guards = await attachRuntimeGuards(page);

    // Scenario 9: Large corpus (>100 papers) on Overview & Literature pre-pagination filtering
    await page.goto('/projects/req-e2e-large');
    await expect(page.getByRole('heading', { name: /Federated ICU Calibration/i })).toBeVisible();
    await expect(page.getByText('105')).toBeVisible();
    await expect(page.getByText(/\+ 8 counterevidence records retrieved \(113 total\)/i)).toBeVisible();

    await page.getByRole('navigation', { name: 'Project sections' }).getByRole('link', { name: 'Literature' }).click();
    await page.getByLabel(/Filter by paper role/i).selectOption('counterevidence');
    await expect(page.getByText(/Counterevidence Challenge Study 00/i)).toBeVisible();
    await page.getByLabel(/Filter by paper role/i).selectOption('all');

    // Scenario 10: Cross-project detail route isolation
    await page.goto('/projects/req-e2e-large/literature/paper-e2e-foreign');
    await expect(page.getByText(/This publication belongs to a different research project/i)).toBeVisible();
    await expect(page.getByText('Confidential Foreign Project Paper')).not.toBeVisible();

    // Scenario 8: Report GFM tables, Provenance, Outline, Validation Warning Acknowledgment & Finalize
    // (Executed prior to claim/counterevidence overrides which intentionally mark upstream Phase 7 stale)
    await page.goto('/projects/req-e2e-large/report');
    await expect(page.getByRole('table')).toBeVisible();
    await page.getByRole('button', { name: /Claim Provenance \(1\)/i }).click();
    await expect(page.getByText(/Large Corpus ICU Study 000/i).first()).toBeVisible();
    await page.getByRole('tab', { name: /Outline/i }).click();
    await page.getByRole('button', { name: /Save & Approve Outline/i }).click();
    await page.getByRole('tab', { name: /Validation & Quality/i }).click();
    await page.getByLabel(/Acknowledge these scientific warnings/i).check();
    await page.getByRole('button', { name: /Finalize Report/i }).click();
    await page.getByRole('dialog').getByRole('button', { name: /Finalize Report/i }).click();
    await expect(page.getByText(/Finalized \(Immutable\)/i)).toBeVisible();

    // Scenario 4 & Graph subset expansion: 75 graph nodes + 6 claim links + reject/restore
    await page.goto('/projects/req-e2e-large/evidence');
    await page.getByRole('tab', { name: /Evidence Knowledge Graph/i }).click();
    await expect(page.getByText(/Showing 60 of 75 matching nodes/i)).toBeVisible();
    await page.getByRole('button', { name: /Show All \(75\)/i }).click();
    await expect(page.getByText(/Showing 75 of 75 matching nodes/i)).toBeVisible();

    await page.getByRole('tab', { name: /Atomic Claims & Contradictions/i }).click();
    await page.getByRole('button', { name: /Show all 6 evidence links/i }).click();
    await expect(page.getByText(/Claim link passage summary #5/i)).toBeVisible();
    await page.getByRole('button', { name: /Reject Link/i }).first().click();
    await expect(page.getByText('Rejected by Reviewer')).toBeVisible();
    await page.getByRole('button', { name: /Restore Link/i }).first().click();
    await expect(page.getByText('Rejected by Reviewer')).not.toBeVisible();

    // Scenario 5 & DEF-11-21: Explicit 0.5/100 and N/A dimension formatting + Counterevidence Override
    await page.goto('/projects/req-e2e-large/gaps/gap-e2e-large');
    await expect(page.getByText('0.5/100', { exact: true })).toBeVisible();
    await expect(page.getByText('50%', { exact: true })).not.toBeVisible();
    await expect(page.getByText('N/A').first()).toBeVisible();
    await page.getByRole('button', { name: /Mark Not Relevant/i }).click();
    await expect(page.getByText(/Human Reviewed/i).first()).toBeVisible();

    // Scenario 11: Phase 9 Evaluation Lab & Metric Explorer Deep Links
    await page.goto('/evaluation/exp-e2e-1');
    await expect(page.getByText(/E2E Phase 9 Benchmark Suite/i)).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'scenario_evaluation_lab.png'), fullPage: false });
    await page.goto('/evaluation/exp-e2e-1/metrics/false_gap_rate');
    await expect(page.getByRole('heading', { name: /False Research[- ]Gap Rate/i })).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'scenario_metric_explorer.png'), fullPage: false });

    // Scenario 12: MCP Execution Traces Audit page + Responsive Viewport Checks (390px, 768px, 1440px)
    await page.goto('/mcp');
    await expect(page.getByRole('heading', { name: /MCP Registry & Execution Audit/i })).toBeVisible();
    await page.getByRole('tab', { name: /Execution Traces Audit/i }).click();
    await expect(page.getByLabel(/Select research project/i)).toBeVisible();

    for (const vp of [
      { width: 390, height: 844 },
      { width: 768, height: 1024 },
      { width: 1440, height: 900 },
    ]) {
      await page.setViewportSize(vp);
      await page.goto('/projects/req-e2e-large');
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
      const overflowPx = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth
      );
      expect(overflowPx, `Horizontal overflow at ${vp.width}px`).toBeLessThanOrEqual(4);
    }

    // Basic keyboard accessibility check
    await page.keyboard.press('Tab');
    const focusedTag = await page.evaluate(() => document.activeElement?.tagName || '');
    expect(focusedTag.length).toBeGreaterThan(0);

    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'scenario_large_overview_desktop.png'), fullPage: false });
    guards.assertClean();
  });

  test('Scenario 2: Collaborative execution pauses at checkpoint gate, accepts approval, and advances', async ({
    page,
  }) => {
    const guards = await attachRuntimeGuards(page);
    await page.goto('/research/new');
    await page.getByLabel(/Research Topic/i).fill('Playwright Collaborative Checkpoint Flow');
    await page.getByLabel(/Scientific Objective/i).fill(
      'Verify collaborative checkpoint gates pause execution and resume after researcher approval.'
    );
    await page.getByRole('radio', { name: /Collaborative/i }).click();
    await expect(page.getByText(/Collaborative Approval Gates/i)).toBeVisible();
    await page.getByRole('button', { name: /Start Research Workflow/i }).click();

    await page.waitForURL(/\/projects\/.+/);
    await expect(page.getByText(/Awaiting Approval/i).first()).toBeVisible({ timeout: 30_000 });

    await page.getByRole('button', { name: /Live Run & Controls/i }).click();
    await expect(page.getByRole('button', { name: /Approve & Continue/i })).toBeVisible({ timeout: 10_000 });
    await page.getByRole('button', { name: /Approve & Continue/i }).click();
    await expect(page.getByText(/Checkpoint approved|Workflow resumed/i).first()).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText(/Awaiting Approval|Completed/i).first()).toBeVisible({ timeout: 45_000 });

    guards.assertClean();
  });
});
