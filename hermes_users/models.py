"""Value types for the user registry: roles, identities and the user record."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

ROLE_ADMIN = "admin"
ROLE_USER = "user"
ROLES = (ROLE_ADMIN, ROLE_USER)

STATUS_ACTIVE = "active"
STATUS_SUSPENDED = "suspended"
STATUSES = (STATUS_ACTIVE, STATUS_SUSPENDED)


@dataclass(frozen=True)
class Identity:
    """One account of a person on a messaging platform (``telegram`` + ``123456``)."""

    platform: str
    user_id: str

    def __post_init__(self) -> None:
        platform = str(self.platform or "").strip().lower()
        user_id = str(self.user_id or "").strip()
        if not platform or not user_id:
            raise ValueError("an identity needs a platform and a user id")
        object.__setattr__(self, "platform", platform)
        object.__setattr__(self, "user_id", user_id)

    @classmethod
    def parse(cls, text: str) -> "Identity":
        """``platform:user_id`` (the user id may itself contain colons)."""
        platform, sep, user_id = str(text or "").partition(":")
        if not sep:
            raise ValueError(f"identity {text!r} must look like platform:user_id (telegram:123456)")
        return cls(platform, user_id)

    def __str__(self) -> str:
        return f"{self.platform}:{self.user_id}"


@dataclass(frozen=True)
class User:
    """A person who may use this install, and the profile home their agent lives in."""

    id: str
    display_name: str
    role: str
    status: str
    profile: str
    identities: tuple[Identity, ...] = ()
    created_at: float = 0.0

    def __post_init__(self) -> None:
        if self.role not in ROLES:
            raise ValueError(f"role must be one of {ROLES}, not {self.role!r}")
        if self.status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}, not {self.status!r}")

    @property
    def is_admin(self) -> bool:
        return self.role == ROLE_ADMIN

    @property
    def is_active(self) -> bool:
        return self.status == STATUS_ACTIVE

    def to_dict(self) -> dict[str, Any]:
        return {
            "display_name": self.display_name, "role": self.role, "status": self.status,
            "profile": self.profile, "created_at": self.created_at,
            "identities": [{"platform": i.platform, "user_id": i.user_id} for i in self.identities],
        }

    @classmethod
    def from_dict(cls, user_id: str, raw: Mapping[str, Any]) -> "User":
        identities = tuple(
            Identity(str(i.get("platform", "")), str(i.get("user_id", "")))
            for i in raw.get("identities") or () if isinstance(i, Mapping)
        )
        return cls(
            id=user_id, display_name=str(raw.get("display_name") or user_id),
            role=str(raw.get("role") or ROLE_USER), status=str(raw.get("status") or STATUS_ACTIVE),
            profile=str(raw.get("profile") or user_id), identities=identities,
            created_at=float(raw.get("created_at") or 0.0),
        )
