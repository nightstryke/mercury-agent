"""Callbacks other subsystems fire into the user registry. They never raise into the caller."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def on_pairing_approved(platform: str, sender_id: str, sender_name: str = "") -> None:
    """An operator approved a pairing request for *sender_id*: with multi-user on, give them a user.

    Only the default-home process reacts: a profile-scoped ``mercury -p alice pairing approve`` is a
    per-profile allowlist change, not a new person."""
    try:
        from mercury_users.service import UserService, _is_default_home
        if not _is_default_home():
            return
        service = UserService()
        if not service.enabled():
            return
        user = service.provision_from_pairing(platform, sender_id, sender_name)
        if user is not None:
            logger.info("provisioned user %s (profile %s) for %s:%s", user.id, user.profile, platform, sender_id)
    except Exception:
        logger.exception("user provisioning after pairing approval failed")
