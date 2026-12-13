"""Multi-user support: several people, one install, one isolated agent home each.

Modules:
  models    -- ``Role``/``Identity``/``User`` value types.
  registry  -- the JSON registry file (default home), its settings and cached snapshot.
  service   -- ``UserService``: init, add/link/suspend/remove users, pairing-driven provisioning.
  shared    -- ``sync``: mirror base model/provider settings and provider keys into user profiles.
  routing   -- user accounts -> ``gateway.profile_routes``; user roles -> slash-command policy.
  hooks     -- ``on_pairing_approved``, fired by the pairing store.

The feature is off until ``users init`` creates a registry, and a registry with no users is off too:
an install that never initialises it behaves exactly as before.
"""

from mercury_users.models import ROLE_ADMIN, ROLE_USER, Identity, User
from mercury_users.registry import UserRegistry, active_snapshot
from mercury_users.service import UserError, UserService

__all__ = ["ROLE_ADMIN", "ROLE_USER", "Identity", "User", "UserError", "UserRegistry", "UserService",
           "active_snapshot"]
