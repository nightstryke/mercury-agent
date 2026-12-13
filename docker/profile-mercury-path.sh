# shellcheck shell=sh
# Installed as /etc/profile.d/mercury.sh. Debian's /etc/profile resets PATH for
# every login shell (`bash -l`, `docker exec <c> bash -l`, ssh, the terminal
# tool's background `bash -lic`), dropping the image's ENV PATH dirs, so bare
# `mercury` exits 127 there. Put them back in the ENV PATH order; dirs a login
# PATH already lists keep their position.
__mercury_dirs="/opt/mercury/.venv/bin /opt/mercury/bin"
# The mercury user's ~/.local/bin (profile wrappers, pip --user, uv tool) lives on
# the mercury-writable data volume: only non-root shells get it, after the venv bin.
[ "$(/usr/bin/id -u)" = 0 ] || __mercury_dirs="/opt/data/.local/bin $__mercury_dirs"
for __mercury_p in $__mercury_dirs; do
    case ":$PATH:" in
        *":$__mercury_p:"*) ;;
        *) PATH="$__mercury_p:$PATH" ;;
    esac
done
unset __mercury_p __mercury_dirs
export PATH
