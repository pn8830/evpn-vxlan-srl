#!/usr/bin/env bash
# Wait until sr_cli answers on every SR Linux node (~30-60 s after deploy).
for node in spine1 spine2 leaf1 leaf2; do
  for i in $(seq 1 60); do
    if sudo docker exec "clab-evpn-srl-${node}" sr_cli "show version" 2>/dev/null | grep -q 'Software Version'; then
      echo "${node} ready (~$((i * 5))s)"
      break
    fi
    sleep 5
  done
done
