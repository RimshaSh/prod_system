"""Connects modules through the event bus. Idempotent; called by the app factory, tests and seed."""

from __future__ import annotations


def register_all() -> None:
    from app.modules.action_items.service import open_mitigations
    from app.modules.incidents.service import register_resolve_guard
    from app.modules.realtime.router import register_subscribers as realtime_subs
    from app.modules.timeline.service import register_subscribers as timeline_subs

    timeline_subs()
    realtime_subs()
    register_resolve_guard(open_mitigations)
