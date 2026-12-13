"""Gateway integration: user accounts become profile routes, user roles become slash-command policy.

``gateway.profile_routes`` already sends a sender to a profile (``user_id`` routes). The registry
feeds that same mechanism: every active user whose profile is not the default one contributes one
route per account. Explicit ``profile_routes`` in config.yaml always win over a derived route for the
same account, so an operator can still pin someone by hand.
"""

from __future__ import annotations

from typing import Any, Iterable, Optional

from mercury_users.registry import Snapshot, UserRegistry, active_snapshot


def derived_routes(snapshot: Snapshot, static_routes: Iterable[Any] = ()) -> list[Any]:
    """One ``ProfileRoute`` per account of every active user that has its own profile."""
    from gateway.profile_routing import ProfileRoute
    pinned = {(r.platform, r.user_id) for r in static_routes
              if r.enabled and r.user_id is not None and r.bot_profile is None}
    routes = []
    for user in snapshot.users:
        if not user.is_active or user.profile == "default":
            continue
        for identity in user.identities:
            if (identity.platform, identity.user_id) in pinned:
                continue
            routes.append(ProfileRoute(
                name=f"user:{user.id}:{identity.platform}:{identity.user_id}",
                platform=identity.platform, profile=user.profile, user_id=identity.user_id))
    return routes


class LiveProfileRoutes(list):
    """``GatewayConfig.profile_routes`` for a default-home gateway: the configured routes plus the
    registry's, re-derived whenever the registry file changes, so ``users add`` takes effect in a
    running gateway without a restart. Behaves as a plain list to every reader."""

    def __init__(self, static_routes: Iterable[Any] = (), registry: Optional[UserRegistry] = None):
        super().__init__()
        self._static = list(static_routes)
        self._registry = registry or UserRegistry()
        self._seen: Optional[Snapshot] = None
        self._refresh()

    @property
    def static_routes(self) -> list:
        """The routes written in config.yaml, without the registry's."""
        return list(self._static)

    def _refresh(self) -> None:
        snap = self._registry.snapshot()
        if snap is self._seen:
            return
        merged = sorted(self._static + derived_routes(snap, self._static), key=lambda r: -r.specificity)
        list.clear(self)
        list.extend(self, merged)
        self._seen = snap

    def __iter__(self):
        self._refresh()
        return list.__iter__(self)

    def __len__(self):
        self._refresh()
        return list.__len__(self)

    def __bool__(self):
        return len(self) > 0

    def __getitem__(self, index):
        self._refresh()
        return list.__getitem__(self, index)

    def __contains__(self, item):
        self._refresh()
        return list.__contains__(self, item)

    def __repr__(self):
        self._refresh()
        return list.__repr__(self)


def with_user_routes(static_routes: list) -> list:
    """Wrap the configured routes for the default-home gateway; any other home keeps them as they are."""
    from mercury_users.service import _is_default_home
    return LiveProfileRoutes(static_routes) if _is_default_home() else static_routes


def overlay_slash_policy(policy: Any, platform: Any) -> Any:
    """Fold user roles into a platform's slash-command policy.

    On a platform where the registry knows at least one account, registry admins may run every
    command and other users only the floor plus ``settings.user_commands``. Platforms the registry
    never mentions (webhooks, API servers) keep the policy exactly as configured."""
    snap = active_snapshot()
    name = str(getattr(platform, "value", platform) or "")
    if not snap.users or not any(i.platform == name for u in snap.users for i in u.identities):
        return policy
    admin_ids = frozenset(i.user_id for u in snap.admins for i in u.identities if i.platform == name)
    if not admin_ids and not policy.enabled:
        return policy
    from dataclasses import replace
    return replace(
        policy, enabled=True, admin_user_ids=policy.admin_user_ids | admin_ids,
        user_allowed_commands=policy.user_allowed_commands | frozenset(snap.settings.user_commands))


__all__ = ["LiveProfileRoutes", "derived_routes", "overlay_slash_policy", "with_user_routes"]
