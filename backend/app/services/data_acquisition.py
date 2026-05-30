from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import Callable
from typing import Any

from fastapi import Request

from backend.app.storage import iso_now


class DataAcquisitionService:
    def __init__(
        self,
        snapshot_factory: Callable[[], dict[str, Any]],
        *,
        interval_seconds: float = 2.0,
    ) -> None:
        self.snapshot_factory = snapshot_factory
        self.interval_seconds = interval_seconds

    async def stream(self, request: Request):
        last_fingerprint = ""
        while not await request.is_disconnected():
            snapshot = self.snapshot_factory()
            fingerprint = self.fingerprint(snapshot)
            if fingerprint != last_fingerprint:
                last_fingerprint = fingerprint
                yield self._event(
                    "dashboard_changed",
                    {
                        "fingerprint": fingerprint,
                        "emitted_at": iso_now(),
                        "acquisition": snapshot.get("acquisition", {}),
                    },
                )
            else:
                yield self._event(
                    "heartbeat",
                    {
                        "fingerprint": fingerprint,
                        "emitted_at": iso_now(),
                        "acquisition": snapshot.get("acquisition", {}),
                    },
                )
            await asyncio.sleep(self.interval_seconds)

    def fingerprint(self, snapshot: dict[str, Any]) -> str:
        latest_analysis = snapshot.get("latest_analysis") or {}
        latest_job = (snapshot.get("jobs") or [{}])[0] if snapshot.get("jobs") else {}
        latest_source = (snapshot.get("source_events") or [{}])[0] if snapshot.get("source_events") else {}
        article_clusters = snapshot.get("article_clusters") or {}
        latest_actions = snapshot.get("latest_actions") or {}
        latest_agentic_loop = snapshot.get("latest_agentic_loop") or {}
        latest_network_ecosystem = snapshot.get("latest_network_ecosystem") or {}
        states = {
            "live_ingest": snapshot.get("live_ingest_scheduler"),
            "article_cluster": snapshot.get("article_cluster_scheduler"),
            "rust_action": snapshot.get("rust_action_scheduler"),
            "agentic_loop": snapshot.get("agentic_loop_scheduler"),
            "network_ecosystem": snapshot.get("network_ecosystem_scheduler"),
        }
        payload = {
            "latest_analysis": [latest_analysis.get("id"), latest_analysis.get("created_at")],
            "latest_job": [
                latest_job.get("id"),
                latest_job.get("status"),
            ],
            "latest_source": [latest_source.get("id"), latest_source.get("created_at")],
            "article_clusters": [article_clusters.get("id"), article_clusters.get("created_at")],
            "latest_actions": [latest_actions.get("id"), latest_actions.get("created_at")],
            "latest_agentic_loop": [
                latest_agentic_loop.get("id"),
                latest_agentic_loop.get("created_at"),
            ],
            "latest_network_ecosystem": [
                latest_network_ecosystem.get("id"),
                latest_network_ecosystem.get("created_at"),
            ],
            "counts": [
                len(snapshot.get("jobs") or []),
                len(snapshot.get("source_events") or []),
                len(snapshot.get("decisions") or []),
            ],
            "states": states,
        }
        raw = json.dumps(payload, sort_keys=True, default=str)
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()

    def _event(self, event: str, payload: dict[str, Any]) -> str:
        return f"event: {event}\ndata: {json.dumps(payload, default=str)}\n\n"
