#!/usr/bin/env bash
# Runs the original Linux daemons against the original MuJoCo BodyServer.
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
upstream="${MICRODUCK_LINUX_ROOT:-/opt/microduck}"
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

finish() {
    local code=$?
    if [[ $code != 0 ]]; then
        scripts/duck-sim log 2>/dev/null | tail -n 25 || true
        scripts/duck-sim simlog 2>/dev/null | tail -n 25 || true
    fi
    scripts/duck-sim down || true
}
trap finish EXIT

scripts/duck-sim up
scripts/duck-sim status
scripts/duck-sim ctl health
scripts/duck-sim drive 0.15 0
scripts/duck-sim drive 0.25 0
scripts/duck-sim realtime
