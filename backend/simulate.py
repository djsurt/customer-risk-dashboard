"""Event simulator CLI — drive the live demo from the terminal.

The backend must be running (make backend / make dev). Examples:

    uv run python simulate.py list
    uv run python simulate.py escalate-stark
    uv run python simulate.py escalate-stark --stagger 2   # one event every 2s
    uv run python simulate.py message acme "Login is down again, this is urgent."
"""

from __future__ import annotations

import argparse
import time

import httpx

from app.scenarios import SCENARIOS, materialize_events

BASE = "http://localhost:8000"


def _post_events(events: list[dict]) -> None:
    r = httpx.post(f"{BASE}/api/events", json={"events": events}, timeout=30)
    r.raise_for_status()
    print(f"  → ingested {len(events)} event(s); affected customers: {r.json()['affected']}")


def run_scenario(scenario_id: str, stagger: float) -> None:
    scenario = SCENARIOS.get(scenario_id)
    if scenario is None:
        raise SystemExit(f"unknown scenario '{scenario_id}'. Try: simulate.py list")
    print(f"Running '{scenario_id}' — {scenario['label']}")
    events = materialize_events(scenario["events"])
    if stagger > 0:
        for ev in events:
            print(f'  "{ev["text"][:70]}"')
            _post_events([ev])
            time.sleep(stagger)
    else:
        _post_events(events)


def main() -> None:
    p = argparse.ArgumentParser(description="Inject events into the risk dashboard.")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="list available scenarios")

    sc = sub.add_parser("message", help="inject a single custom message")
    sc.add_argument("customer", help="customer external_id (e.g. acme)")
    sc.add_argument("text", help="message text")

    for name in SCENARIOS:
        sp = sub.add_parser(name, help=SCENARIOS[name]["label"])
        sp.add_argument("--stagger", type=float, default=0.0, help="seconds between events")

    args = p.parse_args()

    if args.cmd == "list":
        for key, s in SCENARIOS.items():
            print(f"  {key:20} {s['label']}  ({len(s['events'])} events)")
    elif args.cmd == "message":
        _post_events([{"customer_external_id": args.customer, "text": args.text}])
    else:
        run_scenario(args.cmd, getattr(args, "stagger", 0.0))


if __name__ == "__main__":
    main()
