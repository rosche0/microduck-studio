#!/usr/bin/env bash
# Pinned, headless Isaac Lab and Newton tasks from the NVIDIA MicroDuck example.
set -euo pipefail

revision=467b34575a08c73e5da40b9e61f3c3a202221916
upstream="${MICRODUCK_ISAAC_ROOT:-/opt/microduck/isaaclab-467b345}"
studio_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ "$(git -C "$upstream" rev-parse HEAD 2>/dev/null)" == "$revision" && -x "$upstream/.venv/bin/isaaclab" ]] || {
    printf 'Isaac Lab Newton richiede il checkout %s e le sue dipendenze in %s\n' "$revision" "$upstream" >&2
    exit 2
}
cd "$upstream"
export WANDB_MODE=offline PYTHONUNBUFFERED=1
export PYTHONPATH="$studio_root${PYTHONPATH:+:$PYTHONPATH}"
mode="${1:-}"
if [[ "$mode" == list ]]; then
    exec .venv/bin/isaaclab list_envs --keyword MicroDuck --show_presets
fi
case "${2:-}" in
    flat) task=IsaacContrib-Velocity-Flat-MicroDuck ;;
    rough) task=IsaacContrib-Velocity-Rough-MicroDuck ;;
    *) printf 'Scegli flat o rough.\n' >&2; exit 2 ;;
esac
shift 2
case "$mode" in
    train)
        exec .venv/bin/isaaclab train --rl_library rsl_rl --task "$task" --device cuda:0 \
            --logger tensorboard --external_callback training.live_isaaclab.install presets=backlash "$@"
        ;;
    *) printf 'Uso: bash training/isaaclab.sh list|train flat|rough [argomenti]\n' >&2; exit 2 ;;
esac
