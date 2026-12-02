#!/usr/bin/env bash
# Pinned, headless Isaac Lab and Newton tasks from the NVIDIA MicroDuck example.
set -euo pipefail

revision=467b34575a08c73e5da40b9e61f3c3a202221916
upstream="${MICRODUCK_ISAAC_ROOT:-/opt/microduck/isaaclab-467b345}"
studio_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
isaaclab="$upstream/.venv/bin/isaaclab"
if [[ ! -x "$isaaclab" ]]; then
    isaaclab="$upstream/.venv-headless/bin/isaaclab"
fi
[[ "$(git -C "$upstream" rev-parse HEAD 2>/dev/null)" == "$revision" && -x "$isaaclab" ]] || {
    printf 'Isaac Lab Newton richiede il checkout %s e le sue dipendenze in %s\n' "$revision" "$upstream" >&2
    exit 2
}
cd "$upstream"
export WANDB_MODE=offline PYTHONUNBUFFERED=1
export PYTHONPATH="$studio_root${PYTHONPATH:+:$PYTHONPATH}"
mode="${1:-}"
if [[ "$mode" == list ]]; then
    exec "$isaaclab" list_envs --keyword MicroDuck --show_presets
fi
case "${2:-}" in
    flat) task=IsaacContrib-Velocity-Flat-MicroDuck ;;
    rough) task=IsaacContrib-Velocity-Rough-MicroDuck ;;
    *) printf 'Scegli flat o rough.\n' >&2; exit 2 ;;
esac
shift 2
export_onnx() {
    local checkpoint="$1" output="$2"
    "$isaaclab" play --rl_library rsl_rl --task "$task" --device cuda:0 --num_envs 1 \
        --checkpoint "$checkpoint" --external_callback training.live_isaaclab.export_only presets=backlash
    # Each official export may use a sidecar named policy.onnx.data. Embed it before the next export.
    "$(dirname -- "$isaaclab")/python" -c \
        'import sys, onnx; onnx.save_model(onnx.load(sys.argv[1]), sys.argv[2], save_as_external_data=False)' \
        "$(dirname -- "$checkpoint")/exported/policy.onnx" "$output"
}
case "$mode" in
    train)
        exec "$isaaclab" train --rl_library rsl_rl --task "$task" --device cuda:0 \
            --logger tensorboard --external_callback training.live_isaaclab.install presets=backlash "$@"
        ;;
    export)
        [[ "$#" -eq 2 ]] || exit 2
        export_onnx "$1" "$2"
        ;;
    export-pair)
        [[ "$#" -eq 4 ]] || exit 2
        export_onnx "$1" "$2"
        export_onnx "$3" "$4"
        ;;
    *) printf 'Uso: bash training/isaaclab.sh list|train|export|export-pair flat|rough [argomenti]\n' >&2; exit 2 ;;
esac
