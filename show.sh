#!/usr/bin/env bash
# Run one SR Linux command on a node: ./show.sh leaf1 "show network-instance default protocols bgp neighbor"
set -euo pipefail
node="${1:?usage: ./show.sh <node> \"<command>\"}"
cmd="${2:?usage: ./show.sh <node> \"<command>\"}"
echo "### ${node}# ${cmd}"
sudo docker exec "clab-evpn-srl-${node}" sr_cli "$cmd"
