#!/usr/bin/env bash
# Stage 1 checks (SR Linux): interfaces, eBGP underlay, BFD, ECMP route to the other leaf
cd "$(dirname "$0")"
./show.sh leaf1  "show interface brief"
./show.sh leaf1  "show network-instance default protocols bgp neighbor"
./show.sh spine1 "show network-instance default protocols bgp neighbor"
./show.sh leaf1  "info from state /bfd network-instance default peer *"
./show.sh leaf1  "show network-instance default route-table ipv4-unicast prefix 10.0.0.12/32"
./show.sh leaf1  "ping 10.0.0.12 network-instance default -c 3"
