#!/usr/bin/env bash
# Local training and export entry point using the versioned official task registry.
set -euo pipefail

upstream="${MICRODUCK_LINUX_ROOT:-/opt/microduck}/microduck_rl"
studio_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
expected=0daab160d3fb1c2cbaba16a4a19052f36709dd9e
[[ "$(git -C "$upstream" rev-parse HEAD)" == "$expected" ]] || {
    printf 'La revisione mjlab_microduck deve essere %s\n' "$expected" >&2
    exit 2
}
cd "$upstream"
export WANDB_MODE=offline
export PYTHONUNBUFFERED=1
velstand=Mjlab-VelStand-Flat-Backlash-MicroDuck
task="${MICRODUCK_TASK:-$velstand}"
trainer=(.venv/bin/train)
if [[ "${MICRODUCK_LIVE:-0}" == "1" ]]; then
    export PYTHONPATH="$studio_root${PYTHONPATH:+:$PYTHONPATH}"
    trainer=(.venv/bin/python -m training.live_mjlab)
fi

case "${1:-}" in
    smoke)
        shift
        exec "${trainer[@]}" "$task" --env.scene.num-envs 32 \
            --agent.num-steps-per-env 8 --agent.max-iterations 3 --agent.save-interval 1 \
            --agent.experiment-name microduck_lab --agent.run-name victus_smoke \
            --agent.seed 42 --env.seed 42 --agent.logger tensorboard "$@"
        ;;
    train|warm)
        mode="$1"
        shift
        initial_weights=()
        if [[ "$mode" == warm ]]; then
            [[ "$task" == "$velstand" ]] || { printf 'La ripresa da Pollen richiede VelStand.\n' >&2; exit 2; }
            export MICRODUCK_WARM_START=1
            initial_weights=(--init-checkpoint hf://pollen-robotics/microduck-training@64d28ce092253c509b51031ec7ccb53790a00d0d/bundles/velocity2/441tzs6d_3750)
        fi
        exec "${trainer[@]}" "$task" --env.scene.num-envs 128 \
            --agent.logger tensorboard --agent.experiment-name microduck_lab "${initial_weights[@]}" "$@"
        ;;
    export)
        shift
        exec .venv/bin/python scripts/export.py "$task" "$@"
        ;;
    export-pair)
        [[ "$#" -eq 5 ]] || exit 2
        .venv/bin/python scripts/export.py "$task" --checkpoint-file "$2" --onnx-file "$3"
        exec .venv/bin/python scripts/export.py "$task" --checkpoint-file "$4" --onnx-file "$5"
        ;;
    *)
        printf 'Uso: bash training/mjlab.sh smoke|train|warm|export|export-pair [argomenti]\n' >&2
        exit 2
        ;;
esac
