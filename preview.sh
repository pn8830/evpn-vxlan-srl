#!/usr/bin/env bash
# Preview a stage WITHOUT applying it: ./preview.sh 2
# Loads stageN/<node>.cfg into a private candidate, shows the diff, validates it, then discards.
set -euo pipefail
stage="${1:?usage: ./preview.sh <stage-number>}"
cd "$(dirname "$0")"
for cfg in "stage${stage}"/*.cfg; do
  node="$(basename "$cfg" .cfg)"
  echo "=================== ${node}: stage ${stage} preview (not applied) ==================="
  { echo "enter candidate private"; cat "$cfg"; printf 'diff\ncommit validate\ndiscard now\n'; } \
    | sudo docker exec -i "clab-evpn-srl-${node}" sr_cli
done
