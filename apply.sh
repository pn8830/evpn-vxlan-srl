#!/usr/bin/env bash
# Apply one stage to the running SR Linux lab: ./apply.sh 1
# Each stageN/<node>.cfg is loaded into a private candidate and committed with "commit save"
# (commit + save to the startup config). If stageN/hosts.sh exists, it runs afterwards.
set -euo pipefail
stage="${1:?usage: ./apply.sh <stage-number>}"
cd "$(dirname "$0")"
for cfg in "stage${stage}"/*.cfg; do
  node="$(basename "$cfg" .cfg)"
  echo "=== ${node}: applying stage ${stage}"
  { echo "enter candidate private"; cat "$cfg"; echo "commit save"; } \
    | sudo docker exec -i "clab-evpn-srl-${node}" sr_cli
done
if [ -f "stage${stage}/hosts.sh" ]; then
  echo "=== hosts: running stage${stage}/hosts.sh"
  bash "stage${stage}/hosts.sh"
fi
