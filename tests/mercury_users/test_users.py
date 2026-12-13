"""Behaviour contracts for multi-user: registry, provisioning, routing, roles, shared settings."""

from __future__ import annotations

from pathlib import Path

import pytest

from gateway.pairing import PairingStore
from gateway.slash_access import SlashAccessPolicy
from mercury_users import Identity, UserError, UserService
from mercury_users.registry import UserRegistry
from mercury_users.routing import LiveProfileRoutes, derived_routes, overlay_slash_policy
from mercury_users.shared import sync


@pytest.fixture()
def home(tmp_path, monkeypatch):
    """A default home with a config, a provider key and a memory file; Path.home() redirected."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    default_home = tmp_path / ".mercury"
    (default_home / "memories").mkdir(parents=True)
    (default_home / "config.yaml").write_text("model:\n  default: base-model\n")
    (default_home / ".env").write_text("OPENROUTER_API_KEY=sk-base\nTELEGRAM_BOT_TOKEN=bot-secret\n")
    (default_home / "memories" / "MEMORY.md").write_text("owner private memory\n")
    monkeypatch.setenv("MERCURY_HOME", str(default_home))
    return default_home


@pytest.fixture()
def svc(home):
    service = UserService()
    service.init("mike", "Mike", [Identity("telegram", "100")])
    return service


def tg(uid: str) -> Identity:
    return Identity("telegram", uid)


def default_store() -> PairingStore:
    return PairingStore(profile="default")


# ----- init -----------------------------------------------------------------------------------

def test_off_until_initialised(home):
    service = UserService()
    assert not service.enabled()
    assert UserRegistry().snapshot().users == ()


def test_init_makes_the_existing_agent_the_first_admin(svc):
    owner = svc.get("mike")
    assert owner.is_admin and owner.profile == "default"
    assert default_store().is_approved("telegram", "100")


def test_init_twice_is_refused(svc):
    with pytest.raises(UserError, match="already initialised"):
        svc.init("other")


# ----- add_user --------------------------------------------------------------------------------

def test_add_user_gets_an_isolated_profile_without_the_owners_memory(svc, home):
    user = svc.add_user("alice", display_name="Alice", identities=[tg("200")])
    profile_home = home / "profiles" / "alice"
    assert profile_home.is_dir() and user.profile == "alice"
    assert (profile_home / "config.yaml").is_file()
    assert not (profile_home / "memories" / "MEMORY.md").exists()
    assert "owner private memory" in (home / "memories" / "MEMORY.md").read_text()


def test_add_user_does_not_copy_the_messaging_bot_token(svc, home):
    svc.add_user("alice", identities=[tg("200")])
    env = (home / "profiles" / "alice" / ".env").read_text()
    assert "OPENROUTER_API_KEY=sk-base" in env
    assert "TELEGRAM_BOT_TOKEN" not in env


def test_add_user_approves_their_accounts_on_the_shared_bot(svc):
    svc.add_user("alice", identities=[tg("200")])
    assert default_store().is_approved("telegram", "200")


def test_an_account_cannot_belong_to_two_users(svc):
    svc.add_user("alice", identities=[tg("200")])
    with pytest.raises(UserError, match="already belongs to user 'alice'"):
        svc.add_user("bob", identities=[tg("200")])


def test_a_failed_add_leaves_no_profile_behind(svc, home):
    with pytest.raises(UserError):
        svc.add_user("bob", identities=[tg("100")])
    assert not (home / "profiles" / "bob").exists()


def test_user_id_cannot_collide_with_an_existing_profile(svc, home):
    (home / "profiles" / "carol").mkdir(parents=True)
    (home / "profiles" / "carol" / "config.yaml").write_text("")
    with pytest.raises(UserError):
        svc.add_user("carol")


def test_default_is_a_reserved_id(svc):
    with pytest.raises(UserError, match="reserved"):
        svc.add_user("default")


# ----- routing ---------------------------------------------------------------------------------

def test_each_active_user_routes_to_their_own_profile(svc):
    svc.add_user("alice", identities=[tg("200")])
    svc.add_user("bob", identities=[tg("300"), Identity("discord", "9")])
    routes = {(r.platform, r.user_id): r.profile for r in derived_routes(svc.snapshot())}
    assert routes == {("telegram", "200"): "alice", ("telegram", "300"): "bob", ("discord", "9"): "bob"}


def test_the_owner_stays_on_the_default_profile_with_no_route(svc):
    assert derived_routes(svc.snapshot()) == []


def test_a_suspended_user_loses_route_and_access(svc):
    svc.add_user("alice", identities=[tg("200")])
    svc.suspend("alice")
    assert derived_routes(svc.snapshot()) == []
    assert not default_store().is_approved("telegram", "200")
    svc.resume("alice")
    assert [r.profile for r in derived_routes(svc.snapshot())] == ["alice"]
    assert default_store().is_approved("telegram", "200")


def test_an_explicit_route_beats_the_registry_for_the_same_account(svc):
    from gateway.profile_routing import ProfileRoute
    svc.add_user("alice", identities=[tg("200")])
    pinned = ProfileRoute(name="pin", platform="telegram", profile="special", user_id="200")
    assert derived_routes(svc.snapshot(), [pinned]) == []


def test_live_routes_follow_the_registry_without_a_restart(svc):
    routes = LiveProfileRoutes([])
    assert len(routes) == 0
    svc.add_user("alice", identities=[tg("200")])
    assert [r.profile for r in routes] == ["alice"]
    svc.remove_user("alice")
    assert not routes


def test_a_sender_is_matched_to_their_profile_by_the_gateway_matcher(svc):
    svc.add_user("alice", identities=[tg("200")])
    route = derived_routes(svc.snapshot())[0]
    assert route.matches("telegram", chat_id="200", user_id="200")
    assert not route.matches("telegram", chat_id="300", user_id="300")
    assert not route.matches("discord", chat_id="200", user_id="200")


# ----- roles -----------------------------------------------------------------------------------

def _open_policy():
    return SlashAccessPolicy(enabled=False, admin_user_ids=frozenset(), user_allowed_commands=frozenset())


def test_admins_run_every_command_and_users_only_the_allowed_set(svc):
    svc.add_user("alice", identities=[tg("200")])
    policy = overlay_slash_policy(_open_policy(), "telegram")
    assert policy.can_run("100", "config")
    assert not policy.can_run("200", "config")
    assert policy.can_run("200", "new") and policy.can_run("200", "help")


def test_platforms_the_registry_never_mentions_keep_their_policy(svc):
    assert overlay_slash_policy(_open_policy(), "webhook") == _open_policy()


def test_no_registry_means_no_gating(home):
    assert overlay_slash_policy(_open_policy(), "telegram") == _open_policy()


def test_the_last_admin_cannot_be_demoted_suspended_or_removed(svc):
    for act in (lambda: svc.set_role("mike", "user"), lambda: svc.suspend("mike"), lambda: svc.remove_user("mike")):
        with pytest.raises(UserError, match="last active admin"):
            act()
    svc.add_user("alice", role="admin")
    svc.set_role("mike", "user")
    assert not svc.get("mike").is_admin


# ----- removing --------------------------------------------------------------------------------

def test_remove_keeps_the_profile_unless_asked(svc, home):
    svc.add_user("alice", identities=[tg("200")])
    svc.remove_user("alice")
    assert (home / "profiles" / "alice").is_dir()
    assert not default_store().is_approved("telegram", "200")
    svc.add_user("bob", identities=[tg("300")])
    svc.remove_user("bob", delete_profile=True)
    assert not (home / "profiles" / "bob").exists()


# ----- pairing-driven provisioning --------------------------------------------------------------

def test_approving_a_new_sender_creates_their_user_and_profile(svc, home):
    store = default_store()
    code = store.generate_code("telegram", "555", "Dave Smith")
    assert store.approve_code("telegram", code)
    user = svc.snapshot().resolve("telegram", "555")
    assert user is not None and user.profile == "dave-smith" and user.role == "user"
    assert (home / "profiles" / "dave-smith").is_dir()


def test_pairing_does_not_provision_when_multi_user_is_off(home):
    store = default_store()
    code = store.generate_code("telegram", "555", "Dave")
    assert store.approve_code("telegram", code)
    assert not UserService().enabled()
    assert not (home / "profiles").exists()


def test_pairing_does_not_provision_when_auto_provision_is_off(svc, home):
    svc.configure(auto_provision=False)
    store = default_store()
    assert store.approve_code("telegram", store.generate_code("telegram", "555", "Dave"))
    assert svc.snapshot().resolve("telegram", "555") is None


def test_pairing_name_clashes_get_a_numbered_id(svc):
    for uid in ("501", "502"):
        store = default_store()
        assert store.approve_code("telegram", store.generate_code("telegram", uid, "Sam"))
    assert {u.id for u in svc.snapshot().users} == {"mike", "sam", "sam-2"}


def test_a_profile_scoped_approval_does_not_create_users(svc, home, monkeypatch):
    svc.add_user("alice", identities=[tg("200")])
    monkeypatch.setenv("MERCURY_HOME", str(home / "profiles" / "alice"))
    store = PairingStore()
    assert store.approve_code("telegram", store.generate_code("telegram", "777", "Eve"))
    assert UserRegistry().snapshot().resolve("telegram", "777") is None


# ----- shared settings (the hybrid half) ---------------------------------------------------------

def test_sync_mirrors_model_and_provider_keys_but_never_channel_tokens(svc, home):
    svc.add_user("alice", identities=[tg("200")])
    alice = home / "profiles" / "alice"
    (alice / "config.yaml").write_text("model:\n  default: stale\npersonality: pirate\n")
    (home / "config.yaml").write_text("model:\n  default: new-model\n")
    (home / ".env").write_text("OPENROUTER_API_KEY=sk-rotated\nTELEGRAM_BOT_TOKEN=bot-secret\n")
    reports = sync(svc.snapshot())
    assert [r.error for r in reports] == [None]
    import mercury_yaml
    cfg = mercury_yaml.safe_load((alice / "config.yaml").read_text())
    assert cfg["model"]["default"] == "new-model"
    assert cfg["personality"] == "pirate"  # per-user settings survive
    env = (alice / ".env").read_text()
    assert "OPENROUTER_API_KEY=sk-rotated" in env
    assert "TELEGRAM_BOT_TOKEN" not in env


# ----- the --user flag ---------------------------------------------------------------------------

def test_user_flag_selects_the_users_profile(svc):
    from mercury_cli._parser import scan_profile_flag
    svc.add_user("alice", identities=[tg("200")])
    assert scan_profile_flag(["--user", "alice", "chat"]) == ("alice", 2, 0)
    assert scan_profile_flag(["--user=Alice", "chat"]) == ("alice", 1, 0)
    assert scan_profile_flag(["--user", "mike", "chat"]) == ("default", 2, 0)


def test_user_flag_after_a_subcommand_belongs_to_that_subcommand(svc):
    from mercury_cli._parser import scan_profile_flag
    assert scan_profile_flag(["chat", "--user", "alice"]) == (None, 0, None)


def test_user_flag_refuses_unknown_and_suspended_users(svc):
    from mercury_cli._parser import scan_profile_flag
    svc.add_user("alice", identities=[tg("200")])
    svc.suspend("alice")
    for name in ("alice", "nobody"):
        with pytest.raises(SystemExit):
            scan_profile_flag(["--user", name])


def test_new_users_get_the_shared_provider_keys_and_login(svc, home):
    svc.add_user("alice", identities=[tg("200")])
    assert "OPENROUTER_API_KEY=sk-base" in (home / "profiles" / "alice" / ".env").read_text()
    assert svc.warnings == [] or all(isinstance(w, str) for w in svc.warnings)
