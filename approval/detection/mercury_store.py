"""Shell-path patterns for the Mercury home and its protected stores (#109367).

The terminal approval gate (approval.detection.patterns) prompts before destructive verbs reach these
targets; the store list is MERCURY_PROTECTED_SUBPATHS, shared with agent.file_safety's write deny.
"""
import re

from mercury_cli.home_data_layout import MERCURY_PROTECTED_SUBPATHS

# The Mercury home itself and the application-owned stores the file tools refuse to write
# (MERCURY_PROTECTED_SUBPATHS: state.db, sessions/, vault/, ...). Destroying them is recoverable only
# from backup, so destructive shell verbs on these targets prompt; reads and copies OUT stay clean.
_MERCURY_HOME_ROOT = r'(?:~/\.mercury|(?:\$home|\$\{home\})/\.mercury|(?:\$mercury_home|\$\{mercury_home\}))'
_PATH_WORD_END = r'["\']?(?=[\s"\'`;|&<>()]|$)'
# A store, its SQLite sidecars (state.db-wal) or a path inside a directory store (sessions/x.jsonl).
# Neighbours such as state.db.bak or sessions-old.tar are not stores (agent.file_safety agrees).
_MERCURY_STORE_FILE = (
    _MERCURY_HOME_ROOT + r'/(?:' + '|'.join(
        re.escape(sub) + (r'(?:-wal|-shm|-journal)?' if sub.endswith('.db') else r'(?:/[^\s"\'`;|&<>()]*)?')
        for sub in MERCURY_PROTECTED_SUBPATHS) + r')' + _PATH_WORD_END
)
# Overwrites inside credential directories must prompt (vault.key, MCP OAuth tokens, browser cookies).
# New session transcript files stay clean, as before; only the sessions/ root is an overwrite target.
_MERCURY_STORE_ROOT = (
    _MERCURY_HOME_ROOT + r'/(?:' + '|'.join(
        re.escape(sub) + (
            r'(?:-wal|-shm|-journal)?' if sub.endswith('.db')
            else r'/?' if sub == 'sessions' else r'(?:/[^\s"\'`;|&<>()]*)?'
        )
        for sub in MERCURY_PROTECTED_SUBPATHS) + r')' + _PATH_WORD_END
)
_MERCURY_HOME_BARE = rf'{_MERCURY_HOME_ROOT}/?\*?{_PATH_WORD_END}'
_MERCURY_STORE_PATH = rf'(?:{_MERCURY_STORE_FILE}|{_MERCURY_HOME_BARE})'
