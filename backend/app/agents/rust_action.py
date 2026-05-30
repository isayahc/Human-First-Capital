from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Any

from backend.app.storage import Storage


PROJECT_ROOT = Path(__file__).resolve().parents[3]
RUST_AGENT_MANIFEST = PROJECT_ROOT / "rust-action-agent" / "Cargo.toml"


class RustActionAgent:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage

    async def run(self, job_id: str) -> dict[str, Any]:
        self.storage.update_job(
            job_id,
            status="running",
            progress={"stage": "launching_rust_agent", "percent": 12},
        )
        self.storage.add_event(
            job_id,
            "Rust Action Agent",
            "started",
            "Rust action agent started over acquired intelligence memory.",
            {"db_path": str(self.storage.db_path)},
        )

        payload = await self._run_rust_binary(job_id)
        data = self._analysis_data(payload)

        self.storage.update_job(
            job_id,
            progress={"stage": "persisting_actions", "percent": 82},
        )
        analysis = self.storage.create_analysis(
            job_id=job_id,
            title="Rust Action Agent",
            summary=data["executive_summary"],
            request={"kind": "rust_actions", "agent_runtime": "rust"},
            data=data,
        )
        stored_decisions = self._persist_decisions(data, analysis["id"])
        data["stored_decisions"] = stored_decisions
        analysis = self.storage.update_analysis_data(analysis["id"], data) or analysis

        self.storage.update_job(
            job_id,
            status="succeeded",
            progress={"stage": "complete", "percent": 100},
            analysis_id=analysis["id"],
        )
        self.storage.add_event(
            job_id,
            "Rust Action Agent",
            "completed",
            "Rust action recommendations completed and stored.",
            {
                "analysis_id": analysis["id"],
                "actions": len(data.get("actions", [])),
                "stored_decisions": len(stored_decisions),
            },
        )
        return analysis

    async def _run_rust_binary(self, job_id: str) -> dict[str, Any]:
        binary_override = os.getenv("RUST_ACTION_AGENT_BIN")
        if binary_override:
            command = [
                binary_override,
                "--db",
                str(self.storage.db_path),
                "--limit",
                os.getenv("RUST_ACTION_LIMIT", "12"),
            ]
        else:
            command = [
                "cargo",
                "run",
                "--quiet",
                "--manifest-path",
                str(RUST_AGENT_MANIFEST),
                "--",
                "--db",
                str(self.storage.db_path),
                "--limit",
                os.getenv("RUST_ACTION_LIMIT", "12"),
            ]

        timeout = int(os.getenv("RUST_ACTION_AGENT_TIMEOUT_SECONDS", "180"))
        self.storage.update_job(
            job_id,
            progress={"stage": "rust_agent_running", "percent": 38},
        )
        self.storage.add_event(
            job_id,
            "Rust Action Agent",
            "running",
            "Executing Rust action binary.",
            {"command": command[:1], "timeout_seconds": timeout},
        )
        process = await asyncio.create_subprocess_exec(
            *command,
            cwd=str(PROJECT_ROOT),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
        except asyncio.TimeoutError as exc:
            process.kill()
            await process.communicate()
            raise RuntimeError(f"Rust action agent timed out after {timeout}s") from exc

        stderr_text = stderr.decode("utf-8", errors="replace").strip()
        if process.returncode != 0:
            raise RuntimeError(stderr_text or f"Rust action agent exited {process.returncode}")

        if stderr_text:
            self.storage.add_event(
                job_id,
                "Rust Action Agent",
                "stderr",
                "Rust action agent emitted diagnostic output.",
                {"stderr": stderr_text[-2000:]},
            )
        try:
            return json.loads(stdout.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise RuntimeError("Rust action agent did not return valid JSON") from exc

    def _analysis_data(self, payload: dict[str, Any]) -> dict[str, Any]:
        actions = payload.get("actions", [])
        top_score = max([int(action.get("score", 0)) for action in actions], default=0)
        return {
            "kind": "rust_actions",
            "mode": "action_agent",
            "generated_at": payload.get("generated_at"),
            "executive_summary": payload.get(
                "executive_summary",
                f"Rust action agent proposed {len(actions)} actions.",
            ),
            "kpis": {
                "demand_index": top_score,
                "supply_constraint_index": top_score,
                "procurement_velocity": top_score,
                "risk_score": 100 - min(100, top_score),
                "confidence": min(95, 55 + len(actions) * 4),
                "signal_count": len(actions),
            },
            "thesis": [
                "Actions are generated only from acquired data already in the intelligence store.",
                "High-scoring people are turned into outreach or investigation decisions.",
            ],
            "sector_scores": [],
            "signals": [],
            "contracts": [],
            "companies": [],
            "recommended_actions": [
                {
                    "priority": action.get("priority", "medium"),
                    "action": action.get("next_action", ""),
                    "why": action.get("rationale", ""),
                }
                for action in actions[:6]
            ],
            "actions": actions,
            "people_actions": payload.get("people_actions", []),
            "cluster_actions": payload.get("cluster_actions", []),
            "metrics": payload.get("metrics", {}),
        }

    def _persist_decisions(
        self,
        data: dict[str, Any],
        analysis_id: str,
    ) -> list[dict[str, Any]]:
        existing_names = {
            str(decision.get("entity_name", "")).strip().lower()
            for decision in self.storage.list_decisions(limit=200)
        }
        stored = []
        for action in data.get("actions", [])[:8]:
            target_name = str(action.get("target_name", "")).strip()
            target_type = str(action.get("target_type", "person")).strip()
            action_type = str(action.get("action_type", "")).strip()
            score = int(action.get("score", 0))
            if target_type != "person" or action_type not in {"reach_out", "investigate_person"}:
                continue
            if score < 72 or target_name.lower() in existing_names:
                continue
            evidence = [
                f"{item.get('title', 'Untitled')} ({item.get('source', 'unknown source')})"
                for item in action.get("evidence", [])
            ]
            related = action.get("related_people", [])
            decision = self.storage.create_decision(
                {
                    "entity_name": target_name,
                    "entity_type": "person",
                    "status": "reach_out" if action_type == "reach_out" else "investigating",
                    "conviction": score,
                    "recommendation": action.get("next_action", ""),
                    "thesis": "Rust action agent identified this person from acquired data.",
                    "rationale": action.get("rationale", ""),
                    "next_action": action.get("next_action", ""),
                    "evidence": evidence,
                    "risks": ["Generated from acquired source memory; verify before outreach."],
                    "people": related,
                    "source": {
                        "agent": "rust-action-agent",
                        "action_id": action.get("id"),
                        "cluster_id": action.get("cluster_id"),
                    },
                    "analysis_id": analysis_id,
                }
            )
            existing_names.add(target_name.lower())
            stored.append(decision)
        return stored
