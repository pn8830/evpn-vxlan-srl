#!/usr/bin/env bash
# Stage 2 checks (SR Linux): iBGP EVPN overlay sessions to the route-reflector spines
cd "$(dirname "$0")"
./show.sh leaf1  "show network-instance default protocols bgp neighbor"
./show.sh spine1 "show network-instance default protocols bgp neighbor"
./show.sh leaf1  "show network-instance default protocols bgp routes evpn route-type summary"
