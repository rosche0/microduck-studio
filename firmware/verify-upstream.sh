#!/usr/bin/env bash
# Runs the original Linux daemons against the original MuJoCo BodyServer.
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
upstream="${MICRODUCK_LINUX_ROOT:-/opt/microduck}"
export PATH="${CARGO_HOME:-$HOME/.cargo}/bin:$PATH"
command -v cargo >/dev/null || { printf 'Toolchain Rust mancante nella distribuzione WSL.\n' >&2; exit 2; }
export DUCK_SIM_RL="$upstream/microduck_rl"
export DUCK_SIM_STATE="$upstream/twin-verification"
export DUCK_SIM_VIEWER=0
export DUCK_SIM_PORT="${MICRODUCK_TEST_PORT:-17801}"

cd "$upstream/microduck"
test "$(git rev-parse HEAD)" = "1f24c194a72783e678b92df03f457db601e51544"
test "$(git -C "$DUCK_SIM_RL" rev-parse HEAD)" = "0daab160d3fb1c2cbaba16a4a19052f36709dd9e"
"$DUCK_SIM_RL/.venv/bin/python" "$root/models/sources.py" --verify
mkdir -p "$DUCK_SIM_STATE/policies/current"
cp "$root/.sources/microduck-policies/"*.onnx "$DUCK_SIM_STATE/policies/current/"

# The upstream down command also checks for systemd containers. This is a
# plain-process test under an unprivileged user, so those probes must return
# immediately even when WSL provides a controlling terminal.
guard="$(mktemp -d "$DUCK_SIM_STATE/no-prompt-XXXXXX")"
cat > "$guard/sudo" <<'SH'
#!/bin/sh
exec /usr/bin/sudo -n "$@"
SH
chmod 700 "$guard/sudo"
export PATH="$guard:$PATH"

finish() {
    local code=$?
    if [[ $code != 0 ]]; then
        tail -n 25 "$DUCK_SIM_STATE/duck-a.log" "$DUCK_SIM_STATE/body.log" 2>/dev/null || true
    fi
    local teardown=0
    timeout 45s scripts/duck-sim down || teardown=$?
    rm -f -- "$guard/sudo"
    rmdir -- "$guard"
    if [[ $code != 0 ]]; then
        exit "$code"
    fi
    exit "$teardown"
}
trap finish EXIT

scripts/duck-sim up
scripts/duck-sim status
scripts/duck-sim ctl health
scripts/duck-sim drive 0.15 0
scripts/duck-sim drive 0.25 0
scripts/duck-sim realtime
