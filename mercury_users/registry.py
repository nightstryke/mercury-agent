"""The on-disk user registry: one JSON file in the default home, shared by every profile.

The registry belongs to the install, not to a profile, so it lives under the DEFAULT home
(``<default home>/users/registry.json``) whichever profile a process runs as. Writes take a
cross-process file lock and replace the file atomically; readers on the hot path (routing,
slash-command gating) use :meth:`UserRegistry.snapshot`, which re-reads only when the file changed.
"""

from __future__ import annotations

import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterator, Optional

from mercury_constants import get_default_mercury_root
from mercury_users.models import STATUS_ACTIVE, Identity, User
from utils import atomic_json_write

REGISTRY_VERSION = 1

# Config keys copied from the base (default) profile into every user profile by ``users sync``.
DEFAULT_SHARED_CONFIG_KEYS = ("model", "providers", "fallback_model", "fallback_providers", "auxiliary")

# Slash commands a non-admin user may run on top of the always-allowed floor (help, whoami).
DEFAULT_USER_COMMANDS = ("new", "reset", "status", "stop", "retry", "undo", "title", "resume", "usage", "history")

_LOCK_HOLDER = threading.local()


@dataclass(frozen=True)
class Settings:
    """Registry-wide policy."""

    shared_config_keys: tuple[str, ...] = DEFAULT_SHARED_CONFIG_KEYS
    share_provider_env: bool = True
    user_commands: tuple[str, ...] = DEFAULT_USER_COMMANDS
    auto_provision: bool = True


@dataclass(frozen=True)
class Snapshot:
    """An immutable view of the registry at one moment."""

    settings: Settings = field(default_factory=Settings)
    users: tuple[User, ...] = ()

    def get(self, user_id: str) -> Optional[User]:
        return next((u for u in self.users if u.id == user_id), None)

    def by_profile(self, profile: str) -> Optional[User]:
        return next((u for u in self.users if u.profile == profile), None)

    def resolve(self, platform: str, sender_id: str) -> Optional[User]:
        """The ACTIVE user owning this account, or None."""
        wanted = Identity(platform, sender_id)
        return next((u for u in self.users if u.is_active and wanted in u.identities), None)

    def owner_of(self, identity: Identity) -> Optional[User]:
        """The user owning this account whatever their status."""
        return next((u for u in self.users if identity in u.identities), None)

    @property
    def admins(self) -> tuple[User, ...]:
        return tuple(u for u in self.users if u.is_admin and u.is_active)


def registry_path(root: Optional[Path] = None) -> Path:
    return (root or get_default_mercury_root()) / "users" / "registry.json"


def _parse(raw: dict) -> Snapshot:
    cfg = raw.get("settings") or {}
    defaults = Settings()
    settings = Settings(
        shared_config_keys=tuple(cfg.get("shared_config_keys") or defaults.shared_config_keys),
        share_provider_env=bool(cfg.get("share_provider_env", defaults.share_provider_env)),
        user_commands=tuple(cfg.get("user_commands") or defaults.user_commands),
        auto_provision=bool(cfg.get("auto_provision", defaults.auto_provision)),
    )
    users = tuple(User.from_dict(uid, body) for uid, body in (raw.get("users") or {}).items()
                  if isinstance(body, dict))
    return Snapshot(settings=settings, users=users)


def _dump(snapshot: Snapshot) -> dict:
    s = snapshot.settings
    return {
        "version": REGISTRY_VERSION,
        "settings": {
            "shared_config_keys": list(s.shared_config_keys), "share_provider_env": s.share_provider_env,
            "user_commands": list(s.user_commands), "auto_provision": s.auto_provision,
        },
        "users": {u.id: u.to_dict() for u in snapshot.users},
    }


_cache_lock = threading.Lock()
_cache: dict[str, tuple[tuple[int, int], Snapshot]] = {}


class UserRegistry:
    """Reads and mutates the registry file."""

    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path is not None else registry_path()

    def exists(self) -> bool:
        return self.path.is_file()

    def snapshot(self) -> Snapshot:
        """The current registry; cached until the file's mtime or size changes."""
        try:
            stat = self.path.stat()
        except OSError:
            return Snapshot()
        key = (stat.st_mtime_ns, stat.st_size)
        with _cache_lock:
            hit = _cache.get(str(self.path))
            if hit is not None and hit[0] == key:
                return hit[1]
        import json
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            # Fail closed: an unreadable registry grants nobody a route or a role.
            return Snapshot()
        snap = _parse(raw if isinstance(raw, dict) else {})
        with _cache_lock:
            _cache[str(self.path)] = (key, snap)
        return snap

    @contextmanager
    def _locked(self) -> Iterator[None]:
        from mercury_cli.auth import _file_lock
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _file_lock(self.path.with_suffix(".lock"), _LOCK_HOLDER, 10.0,
                        f"Timed out waiting for the user registry lock ({self.path})"):
            yield

    def update(self, mutate: Callable[[Snapshot], Snapshot]) -> Snapshot:
        """Apply *mutate* to the current registry under the lock and persist the result."""
        with self._locked():
            current = self.snapshot() if self.exists() else Snapshot()
            updated = mutate(current)
            if updated != current or not self.exists():
                atomic_json_write(self.path, _dump(updated), mode=0o600)
            return self.snapshot()


def active_snapshot() -> Snapshot:
    """The live registry for hot-path readers; empty (feature off) when none was initialised."""
    return UserRegistry().snapshot()


__all__ = [
    "DEFAULT_SHARED_CONFIG_KEYS",
    "DEFAULT_USER_COMMANDS",
    "STATUS_ACTIVE",
    "Settings",
    "Snapshot",
    "UserRegistry",
    "active_snapshot",
    "registry_path",
]
