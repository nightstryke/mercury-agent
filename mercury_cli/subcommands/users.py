"""``mercury users`` subcommand parser."""

from __future__ import annotations


def cmd_users(args) -> None:
    from mercury_cli.users_cmd import users_command
    users_command(args)


def build_users_parser(subparsers) -> None:
    """Attach the ``users`` subcommand to ``subparsers``."""
    users_parser = subparsers.add_parser(
        "users", help="Manage the people who share this install (one isolated agent home each)",
        description="Multi-user: every user gets their own profile (memory, sessions, skills, "
                    "personality); model settings and provider keys stay shared.")
    sub = users_parser.add_subparsers(dest="users_action")

    init = sub.add_parser("init", help="Turn multi-user on; the existing agent becomes the first admin")
    init.add_argument("owner_id", help="User id for you, the first admin (lowercase letters, digits, - _)")
    init.add_argument("--name", default="", help="Display name")
    init.add_argument("--identity", action="append", default=[], metavar="PLATFORM:ID",
                      help="Your messaging account, e.g. telegram:123456789 (repeatable)")

    sub.add_parser("list", help="List users")

    show = sub.add_parser("show", help="Show one user")
    show.add_argument("user_id")

    add = sub.add_parser("add", help="Create a user with their own profile")
    add.add_argument("user_id", help="User id (also the profile name)")
    add.add_argument("--name", default="", help="Display name")
    add.add_argument("--admin", action="store_true", help="Make this user an admin")
    add.add_argument("--identity", action="append", default=[], metavar="PLATFORM:ID",
                     help="Messaging account, e.g. telegram:123456789 (repeatable)")
    add.add_argument("--clone-from", default="default", metavar="PROFILE",
                     help="Profile whose config, provider keys and skills the new profile starts from")
    add.add_argument("--adopt-profile", default=None, metavar="PROFILE",
                     help="Attach an existing profile instead of creating one")

    link = sub.add_parser("link", help="Add a messaging account to a user")
    link.add_argument("user_id")
    link.add_argument("identity", metavar="PLATFORM:ID")

    unlink = sub.add_parser("unlink", help="Remove a messaging account from a user")
    unlink.add_argument("user_id")
    unlink.add_argument("identity", metavar="PLATFORM:ID")

    role = sub.add_parser("role", help="Change a user's role")
    role.add_argument("user_id")
    role.add_argument("role", choices=["admin", "user"])

    suspend = sub.add_parser("suspend", help="Cut off a user's access without deleting anything")
    suspend.add_argument("user_id")
    resume = sub.add_parser("resume", help="Restore a suspended user")
    resume.add_argument("user_id")

    remove = sub.add_parser("remove", help="Remove a user (their profile is kept unless --delete-profile)")
    remove.add_argument("user_id")
    remove.add_argument("--delete-profile", action="store_true",
                        help="Also delete the user's profile: memory, sessions and files are lost")

    sync = sub.add_parser("sync", help="Copy shared model/provider settings and provider keys into user profiles")
    sync.add_argument("user_id", nargs="?", help="Only this user")

    settings = sub.add_parser("settings", help="Show or change registry-wide settings")
    settings.add_argument("--auto-provision", choices=["on", "off"], default=None,
                          help="Create a user when an operator approves a new pairing request")
    settings.add_argument("--user-commands", default=None, metavar="CMD,CMD",
                          help="Slash commands non-admin users may run (besides /help, /whoami)")
    settings.add_argument("--shared-config-keys", default=None, metavar="KEY,KEY",
                          help="config.yaml keys that `users sync` mirrors from the base profile")
    settings.add_argument("--share-provider-env", choices=["on", "off"], default=None,
                          help="Mirror non-channel .env keys (provider API keys) from the base profile")

    users_parser.set_defaults(func=cmd_users)
