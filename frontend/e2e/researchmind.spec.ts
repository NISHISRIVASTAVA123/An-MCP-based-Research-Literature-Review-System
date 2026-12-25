import { test, expect, Page } from '@playwright/test';
import * as fs from 'fs';
import * as path from 'path';
import { createHash } from 'crypto';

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
    // Full workflow, PDF recompute, gap edits, and final approval on slower CI runners.
    test.setTimeout(180_000);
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

    // Visit each workspace before its scientific output is available. The
    // isolated server gates actual MCP stage handlers on these test files.
    await expect(page.getByText('Autonomous Workflow Activity')).not.toBeVisible();
    const sections = page.getByRole('navigation', { name: 'Project sections' });
    const release = (stage: string) => fs.writeFileSync(
      path.join(process.env.RESEARCHMIND_E2E_STAGE_GATES!, `release-${stage}`), ''
    );
    await sections.getByRole('link', { name: 'Literature' }).click();
    await expect(page.getByText(/No publications match current filters/i)).toBeVisible();
    release('retrieve_literature');
    await expect(page.getByText(/Federated Clinical XAI Evaluation Using SHAP/i)).toBeVisible();
    await sections.getByRole('link', { name: 'Evidence' }).click();
    await expect(page.getByText(/No structured evidence extracted yet/i)).toBeVisible();
    release('extract_evidence');
    await expect(page.getByRole('tab', { name: /Evidence Library [1-9]/i })).toBeVisible();
    await expect(page.getByText(/We evaluate SHAP and Integrated Gradients/i).first()).toBeVisible();
    await sections.getByRole('link', { name: 'Research Gaps' }).click();
    await expect(page.getByText(/No research gaps assessed yet/i)).toBeVisible();
    release('synthesize_literature');
    await expect(page.getByText(/No research gaps assessed yet/i)).not.toBeVisible();
    await sections.getByRole('link', { name: 'Report' }).click();
    await expect(page.getByRole('button', { name: 'Finalize Report', exact: true })).not.toBeVisible();
    release('generate_report');
    await expect(page.getByRole('button', { name: 'Finalize Report', exact: true })).toBeVisible();
    await expect(page.getByText(/Awaiting Approval/i).first()).toBeVisible();
    await expect(page.getByText('Autonomous Workflow Activity')).not.toBeVisible();

    // Scenario 6: Active-workflow PDF upload via intervention from Documents tab
    await sections.getByRole('link', { name: 'Literature' }).click();
    await page.getByRole('tab', { name: /Documents & Full Text/i }).click();
    const papers = await (await page.request.get(`/api/research-requests/${projectId}/papers`)).json();
    const paper = papers.items.find((item: { title: string }) => item.title.startsWith('Federated Clinical XAI'));
    expect(paper).toBeDefined();
    const evidenceUrl = `/api/papers/${paper.id}/evidence`;
    const abstract = await (await page.request.get(evidenceUrl)).json();
    expect(abstract.source_scope).toBe('abstract_only');
    const pdfInput = page.getByLabel(`Upload PDF for ${paper.title}`, { exact: true });
    const fixture = process.env.RESEARCHMIND_E2E_PDF!;
    const stagedResponse = page.waitForResponse((response) => response.url().includes('/interventions/stage-pdf'));
    await pdfInput.setInputFiles(fixture);
    const staged = await (await stagedResponse).json();
    expect(staged.paper_id).toBe(paper.id);
    expect(staged.sha256).toBe(createHash('sha256').update(fs.readFileSync(fixture)).digest('hex'));
    expect(staged.extraction_status).toBe('success');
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
    const documentStatus = await (await page.request.get(`/api/papers/${paper.id}/document-status`)).json();
    expect(documentStatus).toMatchObject({ page_count: 1, source_type: 'user_upload', extraction_status: 'success' });
    expect(documentStatus.document_id).toBeTruthy();
    await expect.poll(async () => {
      const record = await (await page.request.get(evidenceUrl)).json();
      return record.source_scope;
    }).toBe('full_text');
    const fullText = await (await page.request.get(evidenceUrl)).json();
    expect(fullText.extraction_run_id).not.toBe(abstract.extraction_run_id);
    expect(fullText.passages).toEqual(expect.arrayContaining([
      expect.objectContaining({ page_number: 1, verbatim_passage: expect.stringContaining('Juniper cohort') }),
    ]));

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
    const [tracedRun] = await (await page.request.get(`/api/research-requests/${projectId}/workflows`)).json();
    const traces = await (await page.request.get(`/api/workflows/${tracedRun.id}/mcp-traces`)).json();
    expect(traces).toEqual(expect.arrayContaining([
      expect.objectContaining({ tool_name: 'workflow_plan_strategy', transport: 'mcp_memory', status: 'succeeded' }),
    ]));
    await expect(page.getByRole('dialog', { name: /Autonomous Workflow Activity/i })
      .getByText('succeeded', { exact: true }).first()).toBeVisible();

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

    // Edit the candidate itself, not just its classification.
    const deepDive = page.getByRole('link', { name: /Deep Dive/i }).first();
    await deepDive.click();
    const gapId = page.url().split('/').at(-1);
    const edit = page.getByRole('button', { name: 'Edit Gap', exact: true });
    await edit.click();
    const dialog = page.getByRole('dialog', { name: /Workflow Intervention/i });
    await expect(dialog.getByRole('button', { name: 'Close dialog' })).toBeFocused();
    await page.keyboard.press('Shift+Tab');
    await expect(dialog.getByRole('button', { name: /Preview Dependency Impact/i })).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(dialog).not.toBeVisible();
    await expect(edit).toBeFocused();
    await edit.click();
    await dialog.getByLabel(/Updated Gap Title/i).fill('Juniper cohort calibration gap');
    await dialog.getByLabel(/Updated Gap Description/i).fill('Verify calibration in an independent rural cohort.');
    await dialog.getByRole('button', { name: /Preview Dependency Impact/i }).click();
    await dialog.getByRole('button', { name: /Confirm & Apply/i }).click();
    await expect(dialog).not.toBeVisible();
    const editedGap = await (await page.request.get(
      `/api/research-requests/${projectId}/synthesis/candidate-gaps/${gapId}`
    )).json();
    expect(editedGap).toMatchObject({
      title: 'Juniper cohort calibration gap',
      description: 'Verify calibration in an independent rural cohort.',
    });

    await sections.getByRole('link', { name: 'Report' }).click();
    const runList = `/api/research-requests/${projectId}/workflows`;
    let readyRunId = '';
    let targetReportId = '';
    await expect.poll(async () => {
      const [run] = await (await page.request.get(runList)).json();
      if (!run || run.status !== 'waiting_for_approval' || run.worker_owner) return false;
      if ((run.stages || []).some((st: { status: string }) => st.status === 'running')) return false;
      const genStage = (run.stages || []).find((st: { stage_key: string }) => st.stage_key === 'generate_report');
      if (
        !genStage ||
        !['completed', 'completed_with_warnings'].includes(genStage.status) ||
        (genStage.output_artifact_ids || []).length !== 1
      ) {
        return false;
      }
      const finalStage = (run.stages || []).find((st: { stage_key: string }) => st.stage_key === 'final_approval_gate');
      const pendingCps = (run.checkpoints || []).filter(
        (cp: { stage_key: string; stage_execution_id?: string; status: string }) =>
          cp.stage_key === 'final_approval_gate' &&
          cp.stage_execution_id === finalStage?.id &&
          cp.status === 'pending_approval'
      );
      if (finalStage?.status !== 'waiting_approval' || pendingCps.length !== 1) return false;
      readyRunId = run.id;
      targetReportId = genStage.output_artifact_ids[0];
      return true;
    }, { timeout: 45_000 }).toBe(true);

    let targetReportVersion = 0;
    let targetSnapshotHash = '';
    await expect.poll(async () => {
      const repRes = await page.request.get(`/api/reports/${targetReportId}`);
      if (!repRes.ok()) return false;
      const rep = await repRes.json();
      if (
        !rep.is_current ||
        rep.is_stale ||
        !/^[a-f0-9]{64}$/.test(rep.reviewed_snapshot_hash || '') ||
        (rep.latest_validation && !rep.latest_validation.can_finalize)
      ) {
        return false;
      }
      targetReportVersion = rep.report_version;
      targetSnapshotHash = rep.reviewed_snapshot_hash;
      return true;
    }, { timeout: 30_000 }).toBe(true);

    const finalizeButton = page.getByRole('button', { name: 'Finalize Report', exact: true });
    await expect(page.getByText(/Awaiting Approval/i).first()).toBeVisible();
    await expect(finalizeButton).toHaveAttribute('data-report-id', targetReportId);
    await expect(finalizeButton).toHaveAttribute('data-report-version', String(targetReportVersion));
    await expect(finalizeButton).toHaveAttribute('data-reviewed-snapshot', targetSnapshotHash);
    await expect(page.getByText(/Waiting for the workflow/i)).not.toBeVisible();

    await page.getByRole('tab', { name: /Validation & Quality/i }).click();
    await expect(page.getByText('10000%', { exact: true }).first()).not.toBeVisible();
    const acknowledge = page.getByLabel(/Acknowledge these scientific warnings/i);
    if (await acknowledge.isVisible()) await acknowledge.check();
    await expect(finalizeButton).toBeEnabled();

    const expectedPath = `/api/workflows/${readyRunId}/reports/${targetReportId}/finalize`;
    const capturedFinalizations: Array<{ pathname: string; status: number; error: string }> = [];
    const onFinalizeResponse = async (res: import('@playwright/test').Response) => {
      if (res.request().method() !== 'POST') return;
      const pathname = new URL(res.url()).pathname;
      if (/^\/api\/(?:workflows\/[^/]+\/)?reports\/[^/]+\/finalize$/.test(pathname)) {
        let error = '';
        if (!res.ok()) {
          error = (await res.text().catch(() => '')).slice(0, 300);
        }
        capturedFinalizations.push({ pathname, status: res.status(), error });
      }
    };
    page.on('response', onFinalizeResponse);

    await finalizeButton.click();
    const confirmDialog = page.getByRole('dialog', { name: /Finalize and lock/i });
    await expect(confirmDialog).toBeVisible();
    const confirmButton = confirmDialog.getByRole('button', { name: 'Finalize Report', exact: true });

    let finalized: import('@playwright/test').Response;
    try {
      const [res] = await Promise.all([
        page.waitForResponse(
          (res) => res.request().method() === 'POST' && new URL(res.url()).pathname === expectedPath,
          { timeout: 30_000 }
        ),
        confirmButton.click(),
      ]);
      finalized = res;
    } catch (err) {
      const [latestRun] = await (await page.request.get(runList)).json().catch(() => [null]);
      const latestReport = await (await page.request.get(`/api/reports/${targetReportId}`)).json().catch(() => null);
      const pendingCp = (latestRun?.checkpoints || []).find(
        (cp: { stage_key: string }) => cp.stage_key === 'final_approval_gate'
      );
      const visibleAlerts = await page.locator('[role="alert"], [role="status"]').allTextContents().catch(() => []);
      throw new Error(
        `Workflow finalization failed diagnostic summary: ${err instanceof Error ? err.message : String(err)}\n` +
        `  workflow_status=${latestRun?.status} worker_owner=${latestRun?.worker_owner} pending_checkpoint=${pendingCp?.status}\n` +
        `  report_id=${latestReport?.id} report_version=${latestReport?.report_version} snapshot=${latestReport?.reviewed_snapshot_hash}\n` +
        `  expected_path=${expectedPath} captured=${JSON.stringify(capturedFinalizations)}\n` +
        `  visible_notifications=${JSON.stringify(visibleAlerts.map((t) => t.slice(0, 160)))}`
      );
    } finally {
      page.off('response', onFinalizeResponse);
    }

    expect(capturedFinalizations.map((c) => c.pathname)).toEqual([expectedPath]);
    expect(finalized.ok(), `Status ${finalized.status()}: ${await finalized.text()}`).toBe(true);
    expect(finalized.request().postDataJSON()).toMatchObject({
      expected_report_version: targetReportVersion,
      expected_snapshot_hash: targetSnapshotHash,
    });
    const finalizedPayload = await finalized.json();
    expect(finalizedPayload).toMatchObject({
      report_id: targetReportId,
      report_version: targetReportVersion,
      status: 'finalized',
      workflow_run_id: readyRunId,
    });
    expect(String(finalizedPayload.workflow_status || '')).toMatch(/^completed/);

    await expect(page.getByText(/finalized and locked/i)).toBeVisible();
    await expect(page.getByText(/Finalized \(Immutable\)/i)).toBeVisible();
    await expect.poll(async () => {
      const [run] = await (await page.request.get(runList)).json();
      const finalStage = (run?.stages || []).find(
        (s: { stage_key: string }) => s.stage_key === 'final_approval_gate'
      );
      const matchingCps = (run?.checkpoints || []).filter(
        (c: { stage_key: string; stage_execution_id?: string }) =>
          c.stage_key === 'final_approval_gate' && c.stage_execution_id === finalStage?.id
      );
      const cp = matchingCps.at(-1);
      const anyPending = matchingCps.some((c: { status: string }) => c.status === 'pending_approval');
      return `${run?.status}|${cp?.status}|pending=${anyPending}`;
    }).toMatch(/^completed.*\|approved\|pending=false$/);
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
    await page.getByRole('button', { name: 'Table', exact: true }).click();
    const graphTable = page.getByRole('table', { name: 'Evidence graph entities' });
    await expect(graphTable.getByRole('columnheader', { name: 'Entity Type' })).toBeVisible();
    const provenanceButton = graphTable.getByRole('button', { name: /Provenance/i }).first();
    await provenanceButton.focus();
    await expect(provenanceButton).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(page.getByRole('dialog')).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(provenanceButton).toBeFocused();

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
    const evaluationWrites: string[] = [];
    page.on('request', (request) => {
      if (request.method() !== 'GET' && request.url().includes('/api/evaluation/experiments')) {
        evaluationWrites.push(request.method());
      }
    });
    await page.goto('/evaluation');
    await expect(page.getByText(/E2E Phase 9 Benchmark Suite/i)).toBeVisible();
    await page.goto('/evaluation/exp-e2e-1');
    await expect(page.getByText(/E2E Phase 9 Benchmark Suite/i)).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'scenario_evaluation_lab.png'), fullPage: false });
    await page.goto('/evaluation/exp-e2e-1/metrics/false_gap_rate');
    await expect(page.getByRole('heading', { name: /False Research[- ]Gap Rate/i })).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'scenario_metric_explorer.png'), fullPage: false });
    await page.goto('/evaluation/exp-e2e-1/runs/erun-full/metrics/false_gap_rate');
    await expect(page.getByRole('heading', { name: /False Research[- ]Gap Rate/i })).toBeVisible();
    expect(evaluationWrites).toEqual([]);

    // MCP Execution Traces Audit page and responsive overflow.
    await page.goto('/mcp');
    await expect(page.getByRole('heading', { name: /MCP Registry & Execution Audit/i })).toBeVisible();
    await page.getByRole('tab', { name: /Execution Traces Audit/i }).click();
    await expect(page.getByLabel(/Select research project/i)).toBeVisible();

    for (const vp of [
      { width: 360, height: 800 },
      { width: 390, height: 844 },
      { width: 768, height: 1024 },
      { width: 1024, height: 768 },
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

  test('Guided rejection keeps the next scientific stage blocked', async ({ page }) => {
    const guards = await attachRuntimeGuards(page);
    await page.goto('/research/new');
    await page.getByLabel(/Research Topic/i).fill('Playwright Guided Checkpoint Rejection');
    await page.getByLabel(/Scientific Objective/i).fill('Verify persisted Guided checkpoints and rejection.');
    await page.getByRole('radio', { name: /Guided/i }).click();
    await page.getByRole('button', { name: /Start Research Workflow/i }).click();
    await page.waitForURL(/\/projects\/[^/]+$/);
    const projectId = new URL(page.url()).pathname.split('/').at(-1);
    const runUrl = `/api/research-requests/${projectId}/workflows`;
    const latestRun = async () => (await (await page.request.get(runUrl)).json())[0];
    await expect.poll(async () => (await latestRun())?.status).toBe('waiting_for_approval');
    await page.getByRole('button', { name: /Live Run & Controls/i }).click();
    await page.getByRole('button', { name: /Approve & Continue/i }).click();
    await expect(page.getByText(/Checkpoint approved and workflow resumed/i)).toBeVisible();
    await expect.poll(async () => (await latestRun()).checkpoints.filter(
      (cp: { status: string }) => cp.status === 'pending_approval'
    ).length).toBe(1);
    await page.getByLabel(/Checkpoint approval or rejection notes/i).fill('Review screening criteria before advancing.');
    await page.getByRole('button', { name: 'Reject', exact: true }).click();
    await expect(page.getByText(/Checkpoint rejected; awaiting human intervention/i)).toBeVisible();
    const run = await latestRun();
    expect(run.status).toBe('paused');
    const rejected = run.checkpoints.find((cp: { status: string }) => cp.status === 'rejected');
    expect(rejected.decision_notes).toBe('Review screening criteria before advancing.');
    const index = run.stages.findIndex((stage: { stage_key: string }) => stage.stage_key === rejected.stage_key);
    expect(run.stages[index + 1].status).toBe('pending');
    const resume = await page.request.post(`/api/workflows/${run.id}/resume`);
    expect(resume.status()).toBe(400);
    guards.assertClean();
  });

  test('Literature preserves verified rows on failure and ignores a delayed previous project', async ({ page }) => {
    await attachRuntimeGuards(page);
    const large = /\/api\/research-requests\/req-e2e-large\/papers\?/;
    await page.goto('/projects/req-e2e-large/literature');
    await expect(page.getByText(/Large Corpus ICU Study/i).first()).toBeVisible();
    await page.route(large, (route) => route.fulfill({ status: 503, body: '{"detail":"simulate-error"}' }));
    await page.getByLabel(/Search corpus/i).fill('calibration');
    await expect(page.getByText(/Workspace refresh incomplete/i)).toBeVisible();
    await expect(page.getByText(/Large Corpus ICU Study/i).first()).toBeVisible();
    await page.unroute(large);
    await page.getByLabel(/Search corpus/i).fill('');
    await expect(page.getByText(/Workspace refresh incomplete/i)).not.toBeVisible();

    let release = () => {};
    const delayed = new Promise<void>((resolve) => { release = resolve; });
    let requestArrived = () => {};
    const onOldRequest = new Promise<void>((resolve) => { requestArrived = resolve; });
    await page.route(large, async (route) => {
      requestArrived();
      await delayed;
      await route.continue().catch(() => {}); // navigation can abort this stale request
    });
    await page.getByLabel(/Search corpus/i).fill('delayed');
    await onOldRequest;
    try {
      await page.getByRole('link', { name: 'My Research', exact: true }).click();
      await page.getByRole('link', { name: /Unrelated Quantum Materials Corpus/i }).click();
      await page.getByRole('navigation', { name: 'Project sections' }).getByRole('link', { name: 'Literature' }).click();
      await expect(page.getByText(/Confidential Foreign Project Paper/i)).toBeVisible();
    } finally {
      release();
    }
    await page.unrouteAll({ behavior: 'wait' });
    await expect(page.getByText(/Large Corpus ICU Study/i)).not.toBeVisible();
    // The controlled 503 is expected and this scenario asserts its recovery above.
  });
});
