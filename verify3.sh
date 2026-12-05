#!/usr/bin/env bash
# Stage 3 checks (SR Linux): mac-vrf-10 / VNI 10010, Type 3 and Type 2 routes, host1 <-> host2
cd "$(dirname "$0")"
./show.sh leaf1 "show network-instance default protocols bgp routes evpn route-type 3 summary"
echo "### host1# ping -c 3 192.168.10.12"
sudo docker exec clab-evpn-srl-host1 ping -c 3 192.168.10.12
./show.sh leaf1 "show network-instance mac-vrf-10 bridge-table mac-table all"
./show.sh leaf1 "show tunnel-interface vxlan1 vxlan-interface 1 bridge-table multicast-destinations destination"
./show.sh leaf1 "show tunnel-interface vxlan1 vxlan-interface 1 bridge-table unicast-destinations destination"
./show.sh leaf1 "show network-instance default protocols bgp routes evpn route-type 2 summary"
