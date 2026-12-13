"""``mercury --user alice ...``: pick a user's agent home the way ``-p`` picks a profile
(``mercury_cli._parser.scan_profile_flag`` calls :func:`profile_for_user`).

This SELECTS, it does not authenticate: anyone who can run ``mercury`` on this machine can already
pass ``-p alice``. Real separation between people at one keyboard is the OS account boundary; the
registry's job is who may reach the shared messaging bots, the dashboard and the roles.
"""

from __future__ import annotations

from typing import Optional


def profile_for_user(name: str) -> str:
    from mercury_users.registry import active_snapshot
    snap = active_snapshot()
    if not snap.users:
        raise ValueError("--user needs multi-user; run: mercury users init <your-id>")
    user: Optional[object] = snap.get(str(name or "").strip().lower())
    if user is None:
        raise ValueError(f"no such user: {name}")
    if not user.is_active:
        raise ValueError(f"user '{user.id}' is suspended")
    return user.profile
