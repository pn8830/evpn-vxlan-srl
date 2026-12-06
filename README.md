# EVPN-VXLAN Study Lab: Nokia SR Linux 26.7.2 Edition

A 2-spine, 2-leaf EVPN-VXLAN fabric built in **4 stages** (underlay → overlay → L2VNI → L3VNI) on **Nokia SR Linux**,
Nokia's data center fabric OS. **No license needed.** The mapping tables below compare each step with Arista EOS, for
readers who know that platform.

**Status: generated, NOT deployed.** Every stage config was checked with `commit validate` on SR Linux 26.7.2 (originally
written for 24.3.3; four stage 1 lines were ported to the newer syntax): all valid. Runtime behavior is confirmed at first deploy.

Why SR Linux instead of SR OS: the SR OS 22.10 vSIM license was no longer active, so the routers booted in
restricted mode. SR Linux is also the better match for data center roles: it's Nokia's DC fabric NOS.

---

## Files

| File | Purpose |
|---|---|
| `evpn-srl.clab.yml` | Topology (lab name `evpn-srl`), including host3 for stage 4 |
| `gen_configs.py` | **Source of truth**: one data model → all stage configs (`python gen_configs.py`) |
| `stage1/` … `stage4/` | Generated flat `set /` configs, additive per stage (spines only in stages 1–2) |
| `stage3/hosts.sh`, `stage4/hosts.sh` | Host addresses, MTU, gateways (stage 4 also re-runs stage 3) |
| `show.sh`, `wait.sh`, `preview.sh`, `apply.sh`, `verify1-4.sh` | Run one command · wait for boot · diff + validate a stage without applying · apply a stage · per-stage checks |

All scripts use `docker exec … sr_cli`: **no SSH, no password.**

## Deploy and run (when you decide to)

Don't run it alongside another lab. It needs about 5–6 GB, so WSL's current 26 GB is plenty.
```bash
cd ~/labs/evpn-vxlan-srl
sudo containerlab deploy -t evpn-srl.clab.yml
./wait.sh
./preview.sh 1        # diff + commit validate, then discard: nothing applied
./apply.sh 1 && ./verify1.sh
# ... then stages 2, 3, 4 the same way
```
`apply.sh` uses `commit save`, so the config survives a redeploy.

---

## cEOS ↔ SR Linux: what maps to what

### Building blocks

| Concept | cEOS | SR Linux |
|---|---|---|
| Routed port + IP | `interface Ethernet1` / `no switchport` / `ip address` | `interface ethernet-1/1 subinterface 0 ipv4 address …` |
| Routing instance | Implicit default VRF | **`network-instance default`**: interfaces must be **added explicitly** |
| Loopback / router ID | `Loopback0` | **`system0`** |
| **VTEP address** | Separate `Loopback1` | **`system0`** (same as router ID, like SR OS) |
| Config model | Line by line, changes apply immediately | **Candidate + commit** (`enter candidate`, `diff`, `commit validate`, `commit save`) |

### Stage 1: underlay

| Concept | cEOS | SR Linux |
|---|---|---|
| Jumbo MTU | `mtu 9214` (IP MTU) | `interface … mtu 9214` (port MTU) |
| ECMP | `maximum-paths 4 ecmp 4` | `afi-safi ipv4-unicast multipath ebgp maximum-paths 4` + `allow-multiple-as true` |
| BFD | `neighbor … bfd` | `bfd subinterface …` timers (in **µs**: 300000 = 300 ms) + `failure-detection enable-bfd true` |
| Advertise loopbacks | `network` | **Export policy** (`EXPORT-UNDERLAY` + prefix-set `LOOPBACKS`). eBGP needs explicit policies (RFC 8212) |

### Stage 2: EVPN overlay (deliberately different design)

| Concept | Common eBGP overlay design (cEOS) | This lab (SR Linux) |
|---|---|---|
| Overlay type | **eBGP**, loopback to loopback | **iBGP, AS 65500** (`local-as` + `peer-as` on the group) |
| Spines | Pass routes on with `next-hop-unchanged` | **Route reflectors** (`route-reflector client true`, `cluster-id`): iBGP keeps the next hop by default |
| Multihop | `ebgp-multihop 3` | Not needed: iBGP isn't limited to TTL 1 |
| Extended communities | `send-community extended` required | Sent by default |

**Interview gold:** you now have **both standard overlay designs** in your hands. eBGP everywhere (Arista/AVD style)
vs. **eBGP underlay + iBGP overlay with spine RRs** (common in Nokia and Cisco designs). Know the trade-offs:
- **eBGP overlay:** one protocol and one ASN scheme, simple, but the spines need `next-hop-unchanged` and every leaf
  peers with every spine.
- **iBGP + RR:** the RRs reflect routes unchanged, so the next hop is preserved naturally. It's a familiar iBGP/RR
  model and easy to scale with RR clusters, but it means a separate overlay AS and RR redundancy to plan.

### Stage 3: L2VNI

| Concept | cEOS | SR Linux |
|---|---|---|
| L2 segment | `vlan 10` + `router bgp` → `vlan 10` | **`network-instance mac-vrf-10`** (type mac-vrf) |
| Host port | `switchport access vlan 10` | `subinterface 0 type bridged`, added to the mac-vrf |
| VNI | `vxlan vlan 10 vni 10010` | `tunnel-interface vxlan1 vxlan-interface 1 type bridged ingress vni 10010` |
| EVPN instance | Implicit | `protocols bgp-evpn bgp-instance 1` (evi 10) |
| RD / RT | `rd` / `route-target both` | `protocols bgp-vpn bgp-instance 1 route-distinguisher rd …` / `export-rt` + `import-rt` |
| VTEP in underlay | Extra `network 10.1.1.11/32` | **Nothing**: system0 is already advertised |

### Stage 4: L3VNI, anycast gateway

| Concept | cEOS | SR Linux |
|---|---|---|
| Tenant VRF | `vrf instance TENANT-A` | **`network-instance TENANT-A type ip-vrf`** |
| Gateway interface | `interface Vlan10` (SVI) | **`irb0.10`**, added to both mac-vrf-10 and the ip-vrf |
| Anycast gateway | `ip address virtual` + `ip virtual-router mac-address` | `ipv4 address … anycast-gw true` + `anycast-gw virtual-router-id 1` (MAC derived from the ID) |
| Host routes / ARP | Automatic | `arp learn-unsolicited`, `host-route populate dynamic`, `evpn advertise dynamic` |
| L3VNI | `vxlan vrf TENANT-A vni 50001` | `vxlan-interface 50001 type routed ingress vni 50001`, attached to the ip-vrf |
| IP-VRF RT | `route-target import/export evpn` | ip-vrf `bgp-vpn` `export-rt` / `import-rt` 50001:50001 |
| Type 5 | `redistribute connected` | Advertised for the ip-vrf's local subnets |

---

## First-deploy checklist

1. `./wait.sh` reports all 4 nodes ready.
2. `./preview.sh 1` shows a diff and "All changes are valid".
3. After stage 1: `show interface brief` lists ethernet-1/1 and ethernet-1/2 up; BGP neighbors established.
4. After stage 2: EVPN neighbors to 10.0.0.1 / 10.0.0.2 established (iBGP, AS 65500).
5. After stage 4: Type 5 routes for 192.168.10.0/24 and 192.168.20.0/24 appear on leaf1, and host1 → host3 pings.
