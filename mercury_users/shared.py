"""The shared half of the hybrid model: base settings and provider keys every user profile mirrors.

A user's profile starts as a clone of the base (default) profile, so memory, sessions, skills and
personality are theirs from the first message. Model and provider settings, and the non-channel keys
in ``.env`` (provider API keys, tool keys), are meant to be managed once. ``sync`` re-applies them
from the base profile to every active user; everything else in a user's config is left alone, and
messaging-channel keys are never copied (a copied bot token makes two gateways fight over one bot).
"""

from __future__ import annotations

import copy
import logging
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from mercury_constants import get_default_mercury_root
from mercury_users.registry import Snapshot, UserRegistry
from mercury_users.service import OWNER_PROFILE

logger = logging.getLogger(__name__)


@dataclass
class SyncReport:
    user: str
    config_keys: list[str] = field(default_factory=list)
    env_keys: list[str] = field(default_factory=list)
    error: Optional[str] = None


def _assignments(env_path: Path) -> dict[str, str]:
    """``KEY -> raw value`` of a .env, uninterpolated so ``${VAR}`` references copy verbatim."""
    from mercury_cli.dotenv_parser import parse_dotenv_file
    return {k: v for k, v in parse_dotenv_file(env_path) if v is not None}


def _base_env(base_home: Path) -> dict[str, str]:
    """The base .env without messaging-channel keys."""
    from mercury_cli.profile_channels import strip_channel_env_file
    env_path = base_home / ".env"
    if not env_path.is_file():
        return {}
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp) / ".env"
        scratch.write_bytes(env_path.read_bytes())
        strip_channel_env_file(scratch)
        return _assignments(scratch)


def _sync_config(base_home: Path, user_home: Path, keys: tuple[str, ...]) -> list[str]:
    from mercury_cli.config import atomic_config_replace, read_user_config_raw
    base = read_user_config_raw(base_home / "config.yaml") or {}
    raw = read_user_config_raw(user_home / "config.yaml") or {}
    changed: list[str] = []
    for key in keys:
        if key in base:
            if raw.get(key) != base[key]:
                raw[key] = copy.deepcopy(base[key])
                changed.append(key)
        elif key in raw:
            del raw[key]
            changed.append(key)
    if changed:
        atomic_config_replace(user_home / "config.yaml", raw)
    return changed


def _sync_env(base_env: dict[str, str], user_home: Path) -> list[str]:
    from mercury_cli.config import save_env_value
    env_path = user_home / ".env"
    current = _assignments(env_path) if env_path.is_file() else {}
    changed = []
    for key, value in base_env.items():
        if current.get(key) != value:
            save_env_value(key, value, env_path)
            changed.append(key)
    return changed


def sync(snapshot: Optional[Snapshot] = None, *, only: Optional[str] = None) -> list[SyncReport]:
    """Re-apply the base profile's shared settings to every active user (or just *only*)."""
    snap = snapshot or UserRegistry().snapshot()
    from mercury_cli.profiles import get_profile_dir
    base_home = get_default_mercury_root()
    base_env = _base_env(base_home) if snap.settings.share_provider_env else {}
    reports: list[SyncReport] = []
    for user in snap.users:
        if user.profile == OWNER_PROFILE or not user.is_active or (only and user.id != only):
            continue
        report = SyncReport(user.id)
        try:
            user_home = get_profile_dir(user.profile)
            report.config_keys = _sync_config(base_home, user_home, snap.settings.shared_config_keys)
            report.env_keys = _sync_env(base_env, user_home)
        except Exception as exc:  # one broken profile must not stop the rest
            logger.exception("users sync: profile %s failed", user.profile)
            report.error = f"{type(exc).__name__}: {exc}"
        reports.append(report)
    return reports


__all__ = ["SyncReport", "sync"]
