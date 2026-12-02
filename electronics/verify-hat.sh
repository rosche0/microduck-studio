#!/usr/bin/env bash
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
hat="$root/.sources/elec_RPI_Robot_HAT/elec_RPI_Robot_HAT"
output="${1:-$root/runs/electronics}"
mkdir -p "$output/schema"
kicad-cli version
kicad-cli sch export netlist --output "$output/hat-d1.net" "$hat.kicad_sch"
kicad-cli sch erc --format json --output "$output/erc-d1.json" "$hat.kicad_sch"
kicad-cli pcb drc --format json --output "$output/drc-d1.json" "$hat.kicad_pcb"
kicad-cli sch export svg --output "$output/schema" "$hat.kicad_sch"
kicad-cli pcb export svg --mode-single --layers F.Cu,Edge.Cuts --fit-page-to-board \
    --output "$output/pcb-d1.svg" "$hat.kicad_pcb"
ngspice -b "$root/electronics/actuator-stall.cir" | tee "$output/stall.log"
