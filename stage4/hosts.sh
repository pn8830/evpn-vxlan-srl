#!/usr/bin/env bash
# Stage 4 host setup (SR Linux lab): host3 in VLAN 20 + default gateways (anycast gateway on each leaf).
# Re-runs stage3/hosts.sh first, so it also restores host1/host2 after a redeploy. Safe to re-run.
set -euo pipefail
bash "$(dirname "$0")/../stage3/hosts.sh"
echo "=== host3: eth1 192.168.20.13/24, MTU 1500"
sudo docker exec clab-evpn-srl-host3 ip link set eth1 mtu 1500
sudo docker exec clab-evpn-srl-host3 ip addr replace 192.168.20.13/24 dev eth1
sudo docker exec clab-evpn-srl-host3 ip link set eth1 up
for pair in host1:192.168.10.1 host2:192.168.10.1 host3:192.168.20.1; do
  h="${pair%%:*}"; gw="${pair##*:}"
  echo "=== ${h}: default route via ${gw}"
  sudo docker exec "clab-evpn-srl-${h}" ip route replace default via "${gw}" dev eth1
done
