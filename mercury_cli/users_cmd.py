"""``mercury users``: manage the people who share this install."""

from __future__ import annotations

import sys

from mercury_users import Identity, UserError, UserService
from mercury_users.models import ROLE_ADMIN, ROLE_USER


def _identities(values) -> list[Identity]:
    return [Identity.parse(v) for v in values or ()]


def _csv(text: str) -> tuple[str, ...]:
    return tuple(part.strip().lstrip("/") for part in text.split(",") if part.strip())


def _print_user(user, *, detail: bool = False) -> None:
    accounts = ", ".join(str(i) for i in user.identities) or "-"
    print(f"  {user.id:<16} {user.role:<6} {user.status:<10} profile={user.profile:<16} {accounts}")
    if detail:
        print(f"    name: {user.display_name}")


def users_command(args) -> None:
    """Dispatch ``mercury users <action>``."""
    service = UserService()
    action = getattr(args, "users_action", None)
    try:
        handler = _HANDLERS.get(action)
        if handler is None:
            print("Usage: mercury users {init|list|show|add|link|unlink|role|suspend|resume|remove|sync|settings}")
            print("Run 'mercury users --help' for details.")
            return
        handler(service, args)
    except (UserError, ValueError, FileNotFoundError, FileExistsError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


def _init(service, args):
    user = service.init(args.owner_id, args.name, _identities(args.identity))
    print(f"\n  Multi-user is on. {user.id} is the admin and keeps the existing agent (profile 'default').")
    print("  Add people with: mercury users add <id> --identity telegram:<their id>")
    print("  Or let new senders pair as usual: approving a pairing request now creates their user.\n")


def _list(service, args):
    snap = service.snapshot()
    if not snap.users:
        print("\n  Multi-user is off. Turn it on with: mercury users init <your-id>\n")
        return
    print(f"\n  Users ({len(snap.users)}):")
    for user in snap.users:
        _print_user(user)
    print()


def _show(service, args):
    print()
    _print_user(service.get(args.user_id), detail=True)
    print()


def _add(service, args):
    user = service.add_user(
        args.user_id, display_name=args.name, role=ROLE_ADMIN if args.admin else ROLE_USER,
        identities=_identities(args.identity), clone_from=args.clone_from, adopt_profile=args.adopt_profile)
    print(f"\n  Created user {user.id} (profile '{user.profile}').")
    for warning in service.warnings:
        print(f"  Warning: {warning}")
    if user.identities:
        print("  Their messages are now routed to their own agent; a running gateway picks this up on its own.")
    else:
        print(f"  Link an account with: mercury users link {user.id} telegram:<their id>")
    provider = service.external_memory_provider(args.clone_from)
    if provider and not args.adopt_profile:
        print(f"  Note: memory provider '{provider}' is configured. Its settings were copied as they are, so "
              f"{user.id} may share one remote memory bank with {args.clone_from} unless the provider keeps "
              "a separate namespace per profile. Check its docs before giving it to a second person.")
    print()


def _link(service, args):
    user = service.link_identity(args.user_id, Identity.parse(args.identity))
    print(f"\n  Linked {args.identity} to {user.id}.\n")


def _unlink(service, args):
    user = service.unlink_identity(args.user_id, Identity.parse(args.identity))
    print(f"\n  Unlinked {args.identity} from {user.id}.\n")


def _role(service, args):
    user = service.set_role(args.user_id, args.role)
    print(f"\n  {user.id} is now {user.role}.\n")


def _suspend(service, args):
    user = service.suspend(args.user_id)
    print(f"\n  Suspended {user.id}: their accounts are revoked. Their profile is untouched.\n")


def _resume(service, args):
    user = service.resume(args.user_id)
    print(f"\n  Resumed {user.id}.\n")


def _remove(service, args):
    user = service.remove_user(args.user_id, delete_profile=args.delete_profile)
    kept = "" if args.delete_profile else f" Profile '{user.profile}' was kept."
    print(f"\n  Removed {user.id}.{kept}\n")


def _sync(service, args):
    from mercury_users.shared import sync
    reports = sync(service.snapshot(), only=args.user_id.lower() if args.user_id else None)
    if not reports:
        print("\n  No users to sync.\n")
        return
    print()
    for r in reports:
        if r.error:
            print(f"  {r.user:<16} FAILED: {r.error}")
        else:
            print(f"  {r.user:<16} config: {', '.join(r.config_keys) or 'in sync'}; "
                  f"env: {len(r.env_keys)} key(s) updated")
    print()


def _settings(service, args):
    changes = {}
    if args.auto_provision is not None:
        changes["auto_provision"] = args.auto_provision == "on"
    if args.share_provider_env is not None:
        changes["share_provider_env"] = args.share_provider_env == "on"
    if args.user_commands is not None:
        changes["user_commands"] = _csv(args.user_commands)
    if args.shared_config_keys is not None:
        changes["shared_config_keys"] = _csv(args.shared_config_keys)
    settings = service.configure(**changes) if changes else service.snapshot().settings
    print(f"\n  auto_provision:      {'on' if settings.auto_provision else 'off'}")
    print(f"  share_provider_env:  {'on' if settings.share_provider_env else 'off'}")
    print(f"  user_commands:       {', '.join(settings.user_commands)}")
    print(f"  shared_config_keys:  {', '.join(settings.shared_config_keys)}\n")


_HANDLERS = {
    "init": _init, "list": _list, "show": _show, "add": _add, "link": _link, "unlink": _unlink,
    "role": _role, "suspend": _suspend, "resume": _resume, "remove": _remove, "sync": _sync,
    "settings": _settings,
}
