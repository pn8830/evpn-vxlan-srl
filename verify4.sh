#!/usr/bin/env bash
# Stage 4 checks (SR Linux): ip-vrf TENANT-A, anycast gateway (irb0), L3VNI 50001, Type 5, symmetric IRB
cd "$(dirname "$0")"
hping() { echo "### $1# ping -c 2 $2   ($3)"; sudo docker exec "clab-evpn-srl-$1" ping -c 2 -W 2 "$2" | tail -2; }
hping host1 192.168.10.1  "local anycast gateway on leaf1"
hping host1 192.168.10.12 "host2: same subnet, bridged over VNI 10010"
hping host1 192.168.20.13 "host3: other subnet on leaf2, routed over L3VNI 50001"
hping host2 192.168.20.13 "host3: routed locally on leaf2"
./show.sh leaf1 "show interface irb0"
./show.sh leaf1 "show network-instance TENANT-A route-table ipv4-unicast summary"
./show.sh leaf1 "show network-instance default protocols bgp routes evpn route-type 5 summary"
./show.sh leaf1 "show network-instance default protocols bgp routes evpn route-type 2 summary"
./show.sh leaf2 "show arpnd arp-entries"
