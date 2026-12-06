# Notes for Claude: EVPN-VXLAN Nokia SR Linux study lab

Context for resuming work on this lab on any machine. Human-facing docs are in `README.md`.

## What this is
A hands-on study lab built to learn DC fabrics (EVPN-VXLAN) for data center networking interviews. The owner is an
experienced carrier IP/MPLS architect (MP-BGP, VPNs, IS-IS/OSPF, Nokia SR OS) who is new to DC fabrics. Explain
things by bridging from MPLS/VPN and SR OS concepts. The goal is **learning**, not just a working lab.

## Status
Configs for stages 1–4 are generated and pass `commit validate` on SR Linux 26.7.2 (ported from 24.3.3: policy
match, multipath and import/export-policy syntax changed). Lab first deployed 2026-12-06; stages applied one by one.

## Environment
- containerlab in WSL2 (Ubuntu 24.04), image `ghcr.io/nokia/srlinux:26.7.2` (public, no license; always pin a
  version, never `:latest`), node type `ixr-d3l` (the old spelling `ixrd3l` is deprecated). Hosts on
  `busybox:latest`. About 1–1.5 GB RAM per node.
- Lab name `evpn-srl`, so containers are `clab-evpn-srl-<node>`. containerlab `ethN` = `ethernet-1/N`.
- `clab-*/` is the containerlab runtime folder (contains certs/keys) and must stay out of Git.

## Topology (`evpn-srl.clab.yml`)
- spine1/spine2 (underlay AS 65000, system0 10.0.0.1/.2), leaf1 (AS 65001, 10.0.0.11), leaf2 (AS 65002, 10.0.0.12).
- /31 P2P links 10.10.1.0/31, .2/31 (spine1) and 10.10.2.0/31, .2/31 (spine2); spine even, leaf odd.
- host1 on leaf1 e1-3, host2 on leaf2 e1-3, host3 on leaf2 e1-4. host3 sits idle until stage 4.
- **system0 is both router ID and VTEP** (no separate VTEP loopback).

## Stages (configs are additive; apply in order 1 → 4)
1. eBGP underlay in network-instance `default`, BFD (timers in **microseconds**: 300000 × 3), ECMP, MTU 9214.
2. **iBGP EVPN overlay, AS 65500, spines are route reflectors** (a deliberate contrast with eBGP overlay designs).
3. L2VNI: `mac-vrf-10` ↔ VNI 10010 via `tunnel-interface vxlan1 vxlan-interface 1`, Type 2/3 routes.
   Hosts 192.168.10.11/.12.
4. `ip-vrf` TENANT-A with L3VNI 50001, anycast gateway on `irb0`, symmetric IRB, Type 5.
   VLAN 20 / VNI 10020, host3 = 192.168.20.13 on leaf2 only. Stages 3–4 touch leafs only.

## Files and scripts
- `gen_configs.py` is the **source of truth**: one data model → all `stageN/<node>.cfg` (flat `set /` lines).
  Change the generator, re-run `python gen_configs.py`, never hand-edit the generated `.cfg` files.
- `./preview.sh N` (private candidate, `diff`, `commit validate`, `discard now`: nothing applied) ·
  `./apply.sh N` (private candidate + `commit save`, then stageN/hosts.sh) · `./verifyN.sh` ·
  `./show.sh <node> "<cmd>"` · `./wait.sh` (about 30–60 s after deploy).
- Fresh setup: `sudo containerlab deploy -t evpn-srl.clab.yml` → `./wait.sh` → for N in 1..4: preview, apply, verify.

## clab-term (how to write show/verify commands)
The owner runs node commands in **clab-term**, a TUI from https://github.com/pn8830/clab-term (install:
`pipx install git+https://github.com/pn8830/clab-term.git`). Write every "run this on a node" instruction in its
format, ready to paste, instead of `./show.sh` / `docker exec`:
- `<node> <command>` or `[<node> <node> ...] <command>`; patterns `all`, `leaf*`, `spine?`. Short node names
  (`leaf1`, not `clab-evpn-srl-leaf1`). No quotes or escaping: the line goes to the node CLI as typed
  (`leaf1 info flat network-instance default protocols bgp | grep neighbor`).
- SR Linux nodes run `sr_cli "<cmd>"` (no `-c`, so nothing is committed); hosts run `sh -c`
  (`host1 ping -c 3 192.168.10.12`).
- If the cEOS lab (`evpn`) is running at the same time, short names collide: use `evpn-srl/leaf1`.
- `# text` is a printed comment (step markers). Prefer one multi-node line for side-by-side comparison.
- 30 s timeout per command and output appears only at the end: always give a count
  (`leaf1 ping 10.0.0.12 network-instance default -c 3`, `ping -c 3`).
- Not for config (`./apply.sh`, `enter candidate` blocks), interactive sessions (`docker exec -it ... sr_cli`) or
  lab lifecycle (deploy, `./wait.sh`). One-shot from bash: `clab-term leaf1 show network-instance summary`.

## Working rules
- **The owner deploys and applies stages themselves.** Generate and explain configs; deploy or apply only when
  explicitly asked. "Don't deploy" means don't deploy.
- Never print secrets (default credentials, keys, tokens, contents of `clab-*/`).
- From Windows PowerShell, inline `wsl.exe -- bash -c '...'` mangles `$`, pipes and quotes: write a script file
  and run `wsl.exe -- bash /mnt/c/<path>/script.sh`.

## Known gotchas
- `sr_cli -c "<cmd>"` appends a commit. For one-off commands use `sr_cli "<cmd>"`; for config, pipe lines into
  `sr_cli` inside `enter candidate private` (as the scripts do).
- `containerlab deploy --reconfigure` regenerates configs from scratch and wipes all stages.
- Host IPs are lost on redeploy: re-run `bash stage3/hosts.sh` (stage4/hosts.sh calls it too).
