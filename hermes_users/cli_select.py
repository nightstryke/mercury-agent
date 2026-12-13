"""``hermes --user alice ...``: pick a user's agent home the way ``-p`` picks a profile.

This SELECTS, it does not authenticate: anyone who can run ``hermes`` on this machine can already
pass ``-p alice``. Real separation between people at one keyboard is the OS account boundary; the
registry's job is who may reach the shared messaging bots, the dashboard and the roles.
"""

from __future__ import annotations

from typing import Optional


def rewrite_user_flag(argv: list[str]) -> list[str]:
    """Replace ``--user NAME`` / ``--user=NAME`` with ``--profile <that user's profile>``.

    Raises ``ValueError`` for an unknown or suspended user, or a missing value."""
    for index, arg in enumerate(argv):
        if arg == "--user" or arg.startswith("--user="):
            break
    else:
        return argv
    if arg == "--user":
        if index + 1 >= len(argv):
            raise ValueError("--user needs a user id")
        name, width = argv[index + 1], 2
    else:
        name, width = arg.partition("=")[2], 1
    profile = profile_for_user(name)
    return argv[:index] + ["--profile", profile] + argv[index + width:]


def profile_for_user(name: str) -> str:
    from hermes_users.registry import active_snapshot
    snap = active_snapshot()
    if not snap.users:
        raise ValueError("--user needs multi-user; run: hermes users init <your-id>")
    user: Optional[object] = snap.get(str(name or "").strip().lower())
    if user is None:
        raise ValueError(f"no such user: {name}")
    if not user.is_active:
        raise ValueError(f"user '{user.id}' is suspended")
    return user.profile
