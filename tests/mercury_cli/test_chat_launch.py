"""``mercury_cli.chat_launch``: what a plugin's own chat launcher calls around its client process."""
import json
import os
import subprocess

import pytest

from mercury_cli.main import PROJECT_ROOT
from tests.fixtures.child_env import mercury_child_env


def test_exit_summary_names_the_launchers_command(tmp_path, monkeypatch, capsys):
    from mercury_cli.chat_launch import print_exit_summary
    from persistence_assembly import open_persistence, profile_scope
    from tests.fixtures.storage_seed import seed_messages, seed_session
    home = tmp_path / '.mercury'
    home.mkdir()
    monkeypatch.setenv('MERCURY_HOME', str(home))
    with open_persistence(profile_scope(home=home)) as db:
        seed_session(db, '20261110_120000_abc123', 'tui', title='Demo chat')
        seed_messages(db, '20261110_120000_abc123', {'role': 'user', 'content': 'q'},
                      {'role': 'assistant', 'content': 'a'})
        seed_session(db, '20261110_120001_empty0', 'tui')

    print_exit_summary('20261110_120000_abc123', command='mercury demo')
    out = capsys.readouterr().out
    assert '  mercury demo --resume 20261110_120000_abc123\n' in out
    assert '  mercury demo -c "Demo chat"\n' in out
    assert '--tui' not in out

    print_exit_summary('20261110_120001_empty0', command='mercury demo')
    assert capsys.readouterr().out == ''


def test_mercury_command_runs_this_install_without_pythonpath(tmp_path):
    from mercury_cli.chat_launch import mercury_command
    home = tmp_path / '.mercury'
    home.mkdir()
    (home / 'config.yaml').write_text('updates:\n  check: false\n', encoding='utf-8')
    env = mercury_child_env(('PATH',), MERCURY_HOME=str(home), HOME=str(tmp_path))
    child = subprocess.run(mercury_command(['--version']), env=env, cwd=str(tmp_path), capture_output=True,
                           text=True, timeout=60, check=False)
    assert child.returncode == 0, child.stderr
    assert child.stdout.startswith('Mercury Agent v')
    assert f'Install directory: {PROJECT_ROOT}\n' in child.stdout


@pytest.mark.platforms('windows')  # only Windows publishes the launcher as mercury.exe or mercury.cmd
def test_mercury_command_starts_with_a_file_windows_can_start(tmp_path, monkeypatch):
    from mercury_cli import main
    from mercury_cli.chat_launch import mercury_command
    store = tmp_path / 'store'
    python = store / 'py' / 'python.exe'
    python.parent.mkdir(parents=True)
    python.write_bytes(b'')
    (store / 'facts.json').write_text(json.dumps({'packages': {'python': {'entry': 'py'}}}), encoding='utf-8')
    monkeypatch.setenv('MERCURY_RUNTIME_DIR', str(store))
    launchers = tmp_path / 'install' / '.mercury' / 'bin'
    launchers.mkdir(parents=True)
    monkeypatch.setattr(main, 'PROJECT_ROOT', tmp_path / 'install')

    # Only the batch fallback is published: no child process starts it without a shell.
    (launchers / 'mercury.cmd').write_text('@echo off\r\n', encoding='utf-8')
    command = mercury_command(['--version'])
    assert os.path.samefile(command[0], python)
    assert command[-1] == '--version'

    (launchers / 'mercury.exe').write_bytes(b'MZ')
    command = mercury_command(['--version'])
    assert os.path.samefile(command[0], launchers / 'mercury.exe')
    assert command[1:] == ['--version']
