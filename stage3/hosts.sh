#!/usr/bin/env bash
# Stage 3 host setup (SR Linux lab): host1 + host2 in 192.168.10.0/24 (VNI 10010), MTU 1500.
set -euo pipefail
setup_host() {
  local host="$1" addr="$2"
  echo "=== ${host}: eth1 ${addr}, MTU 1500"
  sudo docker exec "clab-evpn-srl-${host}" ip link set eth1 mtu 1500
  sudo docker exec "clab-evpn-srl-${host}" ip addr replace "${addr}" dev eth1
  sudo docker exec "clab-evpn-srl-${host}" ip link set eth1 up
}
setup_host host1 192.168.10.11/24
setup_host host2 192.168.10.12/24
