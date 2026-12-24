"""MCP Stage Execution Adapter — Bridges Persistent Workflow Engine with Live MCP Protocol."""

import time
import uuid
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from backend.app.core.logging import logger
from backend.app.models.workflow import WorkflowStageExecution
from backend.app.services.mcp.client import McpInvocationTimeoutError, McpProtocolClient
from backend.app.services.mcp.tool_contracts import compute_arguments_digest
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.workflow.budget_manager import BudgetExceededError, BudgetManager
from backend.app.services.workflow.recovery_manager import RecoveryManager


class McpToolExecutionAdapter:
    """Executes scientific workflow stages over real MCP ClientSession and logs McpInvocationTraces."""

    def __init__(
        self,
        db: Session,
        transport: Optional[str] = None,
        call_timeout_seconds: float = 90.0,
    ):
        self.db = db
        self.repo = WorkflowRepository(db)
        self.bind_engine = db.get_bind()
        # Use genuine stdio subprocess on file-backed SQLite unless caller overrides (e.g. memory stream in unit mocks)
        if transport:
            self.transport = transport
        else:
            url_str = str(getattr(self.bind_engine, "url", ""))
            self.transport = "stdio" if url_str.startswith("sqlite:///") and ":memory:" not in url_str else "memory"
        self.call_timeout_seconds = call_timeout_seconds

    async def execute_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        workflow_run_id: Optional[str] = None,
        stage: Optional[WorkflowStageExecution] = None,
        timeout_seconds: Optional[float] = None,
    ) -> Dict[str, Any]:
        correlation_id = f"mcp-{uuid.uuid4().hex[:10]}"
        session_id = f"sess-{uuid.uuid4().hex[:8]}"
        digest = compute_arguments_digest(arguments)
        client = McpProtocolClient(
            transport=self.transport,
            bind_engine=self.bind_engine,
            call_timeout_seconds=timeout_seconds or self.call_timeout_seconds,
        )

        started = time.perf_counter()
        query_res_id: Optional[str] = None
        if workflow_run_id and stage and stage.stage_key in ("retrieve_literature", "retrieve_counterevidence"):
            bmgr = BudgetManager(self.db)
            bmgr.check_runtime_within_budget(workflow_run_id)
            res = bmgr.reserve_budget(workflow_run_id, stage.stage_key, "provider_queries", 1.0)
            query_res_id = res.id

        try:
            payload = await client.call_tool(
                tool_name=tool_name,
                arguments=arguments,
                correlation_id=correlation_id,
                timeout_seconds=timeout_seconds,
            )
            if isinstance(payload, dict) and "_budget_exceeded" in payload:
                binfo = payload["_budget_exceeded"] or {}
                raise BudgetExceededError(
                    str(binfo.get("resource_type") or "llm_calls"),
                    float(binfo.get("cap") or 0.0),
                    float(binfo.get("attempted") or 1.0),
                )
            if query_res_id:
                BudgetManager(self.db).commit_reservation(query_res_id)
            latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
            self.repo.create_mcp_trace(
                workflow_run_id=workflow_run_id,
                stage_execution_id=stage.id if stage else None,
                tool_name=tool_name,
                transport=f"mcp_{self.transport}",
                session_id=session_id,
                correlation_id=correlation_id,
                arguments_digest=digest,
                status="succeeded",
                latency_ms=latency_ms,
                result_summary={
                    "keys": sorted(list(payload.keys()))[:20],
                    "stage_status": payload.get("stage_status"),
                },
            )
            if workflow_run_id:
                self.repo.append_event(
                    workflow_run_id=workflow_run_id,
                    event_type="mcp_tool_invoked",
                    message=f"MCP tool '{tool_name}' succeeded via {self.transport} in {latency_ms:.1f}ms.",
                    stage_execution_id=stage.id if stage else None,
                    payload={"tool_name": tool_name, "transport": self.transport, "correlation_id": correlation_id, "latency_ms": latency_ms},
                )
            return payload

        except McpInvocationTimeoutError as timeout_exc:
            if query_res_id:
                BudgetManager(self.db).release_reservation(query_res_id)
            latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
            # Attempt lost-response reconciliation against persistent domain tables before failing
            if workflow_run_id and stage is not None:
                run_obj = self.repo.get_run(workflow_run_id)
                if run_obj is not None:
                    reconciled = RecoveryManager(self.db).reconcile_stage_if_already_persisted(run_obj, stage)
                    if reconciled is not None:
                        self.repo.create_mcp_trace(
                            workflow_run_id=workflow_run_id,
                            stage_execution_id=stage.id,
                            tool_name=tool_name,
                            transport=f"mcp_{self.transport}",
                            session_id=session_id,
                            correlation_id=correlation_id,
                            arguments_digest=digest,
                            status="reconciled",
                            latency_ms=latency_ms,
                            result_summary=reconciled.get("summary") or {},
                            error_message=str(timeout_exc),
                        )
                        if workflow_run_id:
                            self.repo.append_event(
                                workflow_run_id=workflow_run_id,
                                event_type="mcp_tool_invoked",
                                message=f"MCP tool '{tool_name}' response timed out, but persisted artifact was reconciled safely.",
                                severity="warning",
                                stage_execution_id=stage.id,
                                payload={"tool_name": tool_name, "correlation_id": correlation_id, "status": "reconciled"},
                            )
                        return reconciled

            self.repo.create_mcp_trace(
                workflow_run_id=workflow_run_id,
                stage_execution_id=stage.id if stage else None,
                tool_name=tool_name,
                transport=f"mcp_{self.transport}",
                session_id=session_id,
                correlation_id=correlation_id,
                arguments_digest=digest,
                status="timed_out",
                latency_ms=latency_ms,
                error_message=str(timeout_exc),
            )
            raise

        except Exception as exc:
            if query_res_id:
                BudgetManager(self.db).release_reservation(query_res_id)
            latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
            self.repo.create_mcp_trace(
                workflow_run_id=workflow_run_id,
                stage_execution_id=stage.id if stage else None,
                tool_name=tool_name,
                transport=f"mcp_{self.transport}",
                session_id=session_id,
                correlation_id=correlation_id,
                arguments_digest=digest,
                status="failed",
                latency_ms=latency_ms,
                error_message=str(exc),
            )
            raise


async def execute_mcp_workflow_stage(
    db: Session,
    request_id: str,
    run_id: str,
    stage: WorkflowStageExecution,
) -> Dict[str, Any]:
    """Production Phase 10 stage handler executing every stage through genuine MCP ClientSession."""
    run_obj = WorkflowRepository(db).get_run(run_id)
    snap = (run_obj.configuration_snapshot or {}) if run_obj else {}
    # Allow explicit run-level transport selection ("stdio" or "memory"), defaulting to "memory" JSON-RPC
    # when unspecified so unit mocks stay compatible while real stdio subprocess mode is explicitly selectable.
    transport = str(snap.get("mcp_transport") or "memory")
    adapter = McpToolExecutionAdapter(db, transport=transport)
    tool_name = f"workflow_{stage.stage_key}"
    return await adapter.execute_tool(
        tool_name=tool_name,
            arguments={"request_id": request_id, "run_id": run_id, **db.info.get("workflow_fence", {})},
        workflow_run_id=run_id,
        stage=stage,
    )
