"""Connects modules through the event bus. Idempotent; called by the app factory, tests and seed."""

from __future__ import annotations


def register_all() -> None:
    from app.modules.timeline.service import register_subscribers as timeline_subs

    timeline_subs()
