"""User operations: create, link, suspend and remove users, and keep their profiles in step.

A user owns one profile. Every messaging account (:class:`Identity`) a user owns is approved in the
DEFAULT profile's pairing store, because the default profile owns the shared bot and authorization
follows the receiving bot; the profile routes (:mod:`mercury_users.routing`) then send that account's
messages to the user's own profile, where memory, skills, sessions and credentials live.
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import replace
from pathlib import Path
from typing import Iterable, Optional

from mercury_constants import get_default_mercury_root
from mercury_users.models import (
    ROLE_ADMIN, ROLE_USER, ROLES, STATUS_ACTIVE, STATUS_SUSPENDED, Identity, User,
)
from mercury_users.registry import Settings, Snapshot, UserRegistry

logger = logging.getLogger(__name__)

OWNER_PROFILE = "default"
_SLUG_RE = re.compile(r"[^a-z0-9]+")


class UserError(ValueError):
    """A user operation the registry refuses (unknown user, taken identity, last admin...)."""


def _profile_cmds():
    from mercury_cli import profiles
    return profiles


def _is_default_home() -> bool:
    """True when this process runs as the default profile (the registry's gateway-facing owner)."""
    from mercury_constants import get_mercury_home
    try:
        return get_mercury_home().resolve() == get_default_mercury_root().resolve()
    except OSError:
        return False


def _default_pairing_store():
    """The pairing store of the DEFAULT home, whichever profile this process runs as."""
    from gateway.pairing import PairingStore
    return PairingStore(profile="default")


def slugify(name: str, fallback: str = "user") -> str:
    """A valid user/profile id from a display name."""
    slug = _SLUG_RE.sub("-", str(name or "").strip().lower()).strip("-")[:48].strip("-")
    return slug or fallback


def _unique_id(base: str, taken: Iterable[str], profile_exists) -> str:
    taken = set(taken)
    candidate, n = base, 2
    while candidate in taken or candidate == "default" or profile_exists(candidate):
        candidate, n = f"{base}-{n}", n + 1
    return candidate


class UserService:
    """Mutating operations over a :class:`UserRegistry`."""

    def __init__(self, registry: Optional[UserRegistry] = None):
        self.registry = registry or UserRegistry()
        self.warnings: list[str] = []  # post-create steps of the last add_user that failed softly

    # ----- reading -----

    def snapshot(self) -> Snapshot:
        return self.registry.snapshot()

    def enabled(self) -> bool:
        return bool(self.snapshot().users)

    def get(self, user_id: str) -> User:
        user = self.snapshot().get(self._canon(user_id))
        if user is None:
            raise UserError(f"no such user: {user_id}")
        return user

    @staticmethod
    def _canon(user_id: str) -> str:
        return str(user_id or "").strip().lower()

    # ----- setup -----

    def init(self, owner_id: str, display_name: str = "", identities: Iterable[Identity] = ()) -> User:
        """Turn multi-user on: register the install's existing agent (the default profile) as an admin.

        The owner keeps the default profile, so a single-user install keeps all its memory, skills and
        sessions; nothing is moved. Refuses to run twice."""
        if self.enabled():
            raise UserError("multi-user is already initialised (see: users list)")
        owner_id = self._valid_id(owner_id)
        identities = tuple(identities)
        user = User(id=owner_id, display_name=display_name or owner_id, role=ROLE_ADMIN,
                    status=STATUS_ACTIVE, profile=OWNER_PROFILE, identities=identities,
                    created_at=time.time())
        self.registry.update(lambda snap: replace(snap, users=(user,)))
        self._approve(user)
        return user

    # ----- creating -----

    def add_user(self, user_id: str, *, display_name: str = "", role: str = ROLE_USER,
                 identities: Iterable[Identity] = (), clone_from: str = OWNER_PROFILE,
                 adopt_profile: Optional[str] = None) -> User:
        """Create a user and their profile, and approve their accounts on the shared bots.

        The profile starts as a clone of *clone_from*'s config, provider keys and skills, without its
        messaging channels or memory. ``adopt_profile`` instead attaches an existing profile."""
        if not self.enabled():
            raise UserError("multi-user is not initialised; run: users init <owner-id>")
        if role not in ROLES:
            raise UserError(f"role must be one of {ROLES}")
        user_id = self._valid_id(user_id)
        identities = tuple(identities)
        profiles = _profile_cmds()
        snap = self.snapshot()
        if snap.get(user_id) is not None:
            raise UserError(f"user '{user_id}' already exists")
        self._check_identities_free(snap, identities, None)
        profile = adopt_profile or user_id
        if adopt_profile is not None:
            if not profiles.profile_exists(profile):
                raise UserError(f"profile '{profile}' does not exist")
            if snap.by_profile(profiles.normalize_profile_name(profile)) is not None:
                raise UserError(f"profile '{profile}' already belongs to another user")
            profile = profiles.normalize_profile_name(profile)
            created = False
        else:
            if profiles.profile_exists(profile):
                raise UserError(f"a profile named '{profile}' already exists; "
                                f"pick another id or adopt it with --adopt-profile {profile}")
            from mercury_cli.profile_provision import ProfileCreateRequest, provision_profile
            provisioned = provision_profile(ProfileCreateRequest(
                name=profile, clone_from=clone_from, clone_config=True, alias=False,
                description=f"Mercury user {display_name or user_id}"))
            created = True
            self.warnings = list(provisioned.warnings)
            self._scrub_personal_state(provisioned.path)
        user = User(id=user_id, display_name=display_name or user_id, role=role, status=STATUS_ACTIVE,
                    profile=profile, identities=identities, created_at=time.time())
        try:
            self.registry.update(lambda s: self._with_user(s, user, identities))
        except BaseException:
            if created:
                profiles.delete_profile(profile, yes=True)
            raise
        self._approve(user)
        return user

    def provision_from_pairing(self, platform: str, sender_id: str, sender_name: str = "") -> Optional[User]:
        """Called when an operator approves a pairing request: give a first-time sender their own user.

        Does nothing when multi-user is off, auto-provisioning is off, or the account already belongs
        to a user (a re-approval of a suspended user stays suspended until ``users resume``)."""
        snap = self.snapshot()
        if not snap.users or not snap.settings.auto_provision:
            return None
        identity = Identity(platform, sender_id)
        if snap.owner_of(identity) is not None:
            return None
        profiles = _profile_cmds()
        base = slugify(sender_name, fallback=slugify(f"{identity.platform}-{identity.user_id}"))
        user_id = _unique_id(base, (u.id for u in snap.users), profiles.profile_exists)
        try:
            return self.add_user(user_id, display_name=sender_name or user_id, identities=(identity,))
        except Exception:
            logger.exception("could not provision a user for %s", identity)
            return None

    # ----- changing -----

    def link_identity(self, user_id: str, identity: Identity) -> User:
        user = self.get(user_id)
        self._check_identities_free(self.snapshot(), (identity,), user.id)
        updated = replace(user, identities=user.identities + (identity,)) if identity not in user.identities else user
        self.registry.update(lambda s: self._replace(s, updated))
        if updated.is_active:
            self._approve(updated)
        return updated

    def unlink_identity(self, user_id: str, identity: Identity) -> User:
        user = self.get(user_id)
        if identity not in user.identities:
            raise UserError(f"{identity} is not linked to {user.id}")
        updated = replace(user, identities=tuple(i for i in user.identities if i != identity))
        self.registry.update(lambda s: self._replace(s, updated))
        self._revoke_identities((identity,))
        return updated

    def set_role(self, user_id: str, role: str) -> User:
        if role not in ROLES:
            raise UserError(f"role must be one of {ROLES}")
        user = self.get(user_id)
        if user.is_admin and role != ROLE_ADMIN:
            self._require_another_admin(user)
        updated = replace(user, role=role)
        self.registry.update(lambda s: self._replace(s, updated))
        return updated

    def suspend(self, user_id: str) -> User:
        user = self.get(user_id)
        if user.is_admin:
            self._require_another_admin(user)
        updated = replace(user, status=STATUS_SUSPENDED)
        self.registry.update(lambda s: self._replace(s, updated))
        self._revoke_identities(user.identities)
        return updated

    def resume(self, user_id: str) -> User:
        user = self.get(user_id)
        updated = replace(user, status=STATUS_ACTIVE)
        self.registry.update(lambda s: self._replace(s, updated))
        self._approve(updated)
        return updated

    def remove_user(self, user_id: str, *, delete_profile: bool = False) -> User:
        """Drop a user and revoke their accounts. Their profile (memory, sessions) is KEPT unless
        ``delete_profile`` is set, so an accidental removal loses nothing."""
        user = self.get(user_id)
        if user.is_admin:
            self._require_another_admin(user)
        if delete_profile and user.profile == OWNER_PROFILE:
            raise UserError("the default profile cannot be deleted")
        self.registry.update(lambda s: replace(s, users=tuple(u for u in s.users if u.id != user.id)))
        self._revoke_identities(user.identities)
        if delete_profile:
            _profile_cmds().delete_profile(user.profile, yes=True)
        return user

    def configure(self, **changes) -> Settings:
        """Update registry-wide settings (``auto_provision``, ``user_commands``, ``shared_config_keys``,
        ``share_provider_env``)."""
        allowed = {"auto_provision", "user_commands", "shared_config_keys", "share_provider_env"}
        unknown = set(changes) - allowed
        if unknown:
            raise UserError(f"unknown setting(s): {', '.join(sorted(unknown))}")
        self.registry.update(lambda s: replace(s, settings=replace(s.settings, **changes)))
        return self.snapshot().settings

    # ----- internals -----

    @staticmethod
    def _scrub_personal_state(profile_home: Path) -> None:
        """A profile clone carries the source's built-in memory (MEMORY.md) and user profile (USER.md).
        Those describe the source's person; a new user starts with none."""
        for name in ("MEMORY.md", "USER.md"):
            (profile_home / "memories" / name).unlink(missing_ok=True)

    @staticmethod
    def external_memory_provider(profile: str = OWNER_PROFILE) -> Optional[str]:
        """The external memory provider a profile is configured with, if any. A clone copies the
        provider's settings as they are, so users cloned from this profile may share one remote
        memory bank unless the provider namespaces per profile (its ``on_profile_created`` hook)."""
        from mercury_cli.profile_memory_config import _load_config_dict, active_memory_provider
        return active_memory_provider(_load_config_dict(_profile_cmds().get_profile_dir(profile)))

    @staticmethod
    def _valid_id(user_id: str) -> str:
        canon = str(user_id or "").strip().lower()
        if canon == "default":
            raise UserError("'default' is reserved")
        try:
            profiles = _profile_cmds()
            profiles.validate_profile_name(canon)
        except ValueError as exc:
            raise UserError(str(exc)) from exc
        return canon

    @staticmethod
    def _check_identities_free(snap: Snapshot, identities: Iterable[Identity], owner_id: Optional[str]) -> None:
        for identity in identities:
            holder = snap.owner_of(identity)
            if holder is not None and holder.id != owner_id:
                raise UserError(f"{identity} already belongs to user '{holder.id}'")

    @staticmethod
    def _with_user(snap: Snapshot, user: User, identities: Iterable[Identity]) -> Snapshot:
        if snap.get(user.id) is not None:
            raise UserError(f"user '{user.id}' already exists")
        UserService._check_identities_free(snap, identities, None)
        return replace(snap, users=snap.users + (user,))

    @staticmethod
    def _replace(snap: Snapshot, user: User) -> Snapshot:
        return replace(snap, users=tuple(user if u.id == user.id else u for u in snap.users))

    def _require_another_admin(self, user: User) -> None:
        others = [u for u in self.snapshot().admins if u.id != user.id]
        if not others:
            raise UserError(f"'{user.id}' is the last active admin; make another user an admin first")

    def _approve(self, user: User) -> None:
        store = _default_pairing_store()
        for identity in user.identities:
            store.approve_user(identity.platform, identity.user_id, user.display_name)

    @staticmethod
    def _revoke_identities(identities: Iterable[Identity]) -> None:
        store = _default_pairing_store()
        for identity in identities:
            store.revoke(identity.platform, identity.user_id)


def service() -> UserService:
    return UserService()


__all__ = ["OWNER_PROFILE", "UserError", "UserService", "service", "slugify"]
