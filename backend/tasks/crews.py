"""Celery tasks for crew execution.

Each task creates a sync DB session, updates the AgentRun record with status
transitions, and invokes the corresponding CrewAI crew (stubbed for now).
"""

from __future__ import annotations

import traceback
from datetime import UTC, datetime

from backend.core.database import sync_session_factory
from backend.models.agent_run import AgentRun
from backend.tasks.celery_app import celery

# Crew dispatcher map — will be wired to real CrewAI crews in Phase 5+
CREW_REGISTRY: dict[str, callable] = {}


def _run_crew(run_id: str, tenant_id: str) -> None:
    """Core logic: load AgentRun, execute the crew, persist results."""
    with sync_session_factory() as session:
        run = session.get(AgentRun, run_id)
        if not run:
            return

        run.status = "running"
        run.started_at = datetime.now(UTC)
        session.commit()

    try:
        crew_fn = CREW_REGISTRY.get(run.crew_name)
        if crew_fn:
            result = crew_fn(
                input_data=run.input_data,
                tenant_id=tenant_id,
            )
        else:
            # Stub — return a placeholder until real crews are built
            result = {
                "status": "completed",
                "message": f"Crew '{run.crew_name}' executed (stub)",
            }

        completed_at = datetime.now(UTC)
        with sync_session_factory() as session:
            run = session.get(AgentRun, run_id)
            run.status = "completed"
            run.output_data = result
            run.completed_at = completed_at
            run.duration_seconds = (completed_at - run.started_at).total_seconds()
            session.commit()

    except Exception:
        error = traceback.format_exc()
        with sync_session_factory() as session:
            run = session.get(AgentRun, run_id)
            run.status = "failed"
            run.error_message = error
            run.completed_at = datetime.now(UTC)
            if run.started_at:
                run.duration_seconds = (run.completed_at - run.started_at).total_seconds()
            session.commit()
        raise


@celery.task(name="backend.tasks.crews.execute_crew", bind=True, max_retries=2)
def execute_crew(self, run_id: str, tenant_id: str) -> dict:
    """Generic crew dispatcher — routes to the correct pillar task."""
    _run_crew(run_id, tenant_id)
    return {"run_id": run_id, "status": "completed"}


@celery.task(name="backend.tasks.crews.execute_triage")
def execute_triage(run_id: str, tenant_id: str) -> dict:
    _run_crew(run_id, tenant_id)
    return {"run_id": run_id, "pillar": "triage"}


@celery.task(name="backend.tasks.crews.execute_maintenance")
def execute_maintenance(run_id: str, tenant_id: str) -> dict:
    _run_crew(run_id, tenant_id)
    return {"run_id": run_id, "pillar": "maintenance"}


@celery.task(name="backend.tasks.crews.execute_change_mgmt")
def execute_change_mgmt(run_id: str, tenant_id: str) -> dict:
    _run_crew(run_id, tenant_id)
    return {"run_id": run_id, "pillar": "change_mgmt"}


@celery.task(name="backend.tasks.crews.execute_release")
def execute_release(run_id: str, tenant_id: str) -> dict:
    _run_crew(run_id, tenant_id)
    return {"run_id": run_id, "pillar": "release"}


@celery.task(name="backend.tasks.crews.execute_reporting")
def execute_reporting(run_id: str, tenant_id: str) -> dict:
    _run_crew(run_id, tenant_id)
    return {"run_id": run_id, "pillar": "reporting"}
