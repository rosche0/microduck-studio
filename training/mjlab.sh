#!/usr/bin/env bash
# Local training and export entry point using the versioned official task registry.
set -euo pipefail

upstream="${MICRODUCK_LINUX_ROOT:-/opt/microduck}/microduck_rl"
expected=0daab160d3fb1c2cbaba16a4a19052f36709dd9e
[[ "$(git -C "$upstream" rev-parse HEAD)" == "$expected" ]] || {
    printf 'La revisione mjlab_microduck deve essere %s\n' "$expected" >&2
    exit 2
}
cd "$upstream"
export WANDB_MODE=offline
task="${MICRODUCK_TASK:-Mjlab-VelStand-Flat-Backlash-MicroDuck}"

case "${1:-}" in
    smoke)
        shift
        exec .venv/bin/train "$task" --env.scene.num-envs 32 \
            --agent.num-steps-per-env 8 --agent.max-iterations 3 --agent.save-interval 1 \
            --agent.experiment-name microduck_lab --agent.run-name victus_smoke \
            --agent.seed 42 --env.seed 42 --agent.logger tensorboard "$@"
        ;;
    train)
        shift
        exec .venv/bin/train "$task" --env.scene.num-envs 128 \
            --agent.logger tensorboard --agent.experiment-name microduck_lab "$@"
        ;;
    export)
        shift
        exec .venv/bin/python scripts/export.py "$task" "$@"
        ;;
    *)
        printf 'Uso: bash training/mjlab.sh smoke|train|export [argomenti mjlab]\n' >&2
        exit 2
        ;;
esac
