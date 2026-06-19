from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.scenarios import SCENARIOS, materialize_events
from app.service import ingest_and_notify

router = APIRouter(tags=["simulate"])


@router.get("/simulate/scenarios")
def list_scenarios() -> list[dict]:
    return [
        {"id": key, "label": s["label"], "description": s["description"], "event_count": len(s["events"])}
        for key, s in SCENARIOS.items()
    ]


@router.post("/simulate/{scenario_id}")
async def run_scenario(scenario_id: str) -> dict:
    scenario = SCENARIOS.get(scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail=f"unknown scenario '{scenario_id}'")
    events = materialize_events(scenario["events"])
    affected = await ingest_and_notify(events)
    return {
        "ok": True,
        "scenario": scenario_id,
        "events_injected": len(events),
        "affected": affected,
    }
