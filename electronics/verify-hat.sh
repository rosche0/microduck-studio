#!/usr/bin/env bash
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
hat="$root/.sources/elec_RPI_Robot_HAT/elec_RPI_Robot_HAT"
output="$root/runs/electronics"
mkdir -p "$output"
kicad-cli version
kicad-cli sch export netlist --output "$output/hat-d1.net" "$hat.kicad_sch"
kicad-cli sch erc --format json --output "$output/erc-d1.json" "$hat.kicad_sch"
kicad-cli pcb drc --format json --output "$output/drc-d1.json" "$hat.kicad_pcb"
ngspice -b "$root/electronics/actuator-stall.cir" | tee "$output/stall.log"
