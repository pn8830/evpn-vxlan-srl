"""Generate Nokia SR Linux 26.7 configs (flat `set /` lines) for stages 1-4 from one data model.

Run:  python gen_configs.py      -> writes stage1/ .. stage4/ <node>.cfg
Same topology, ASNs and addressing as the cEOS lab, with two deliberate SR Linux-style differences:
  * VTEP = system0 address (router ID and VTEP are the same address, like SR OS)
  * EVPN overlay = iBGP AS 65500 with the spines as route reflectors (cEOS lab uses an eBGP overlay)
Each stage file only ADDS to the previous stages. All syntax was validated on SR Linux 26.7.2.
"""
from pathlib import Path

SPINE_AS, OVERLAY_AS = 65000, 65500
NODES = {
    "spine1": {"role": "spine", "asn": SPINE_AS, "system": "10.0.0.1"},
    "spine2": {"role": "spine", "asn": SPINE_AS, "system": "10.0.0.2"},
    "leaf1": {"role": "leaf", "asn": 65001, "system": "10.0.0.11", "hosts": [("ethernet-1/3", 10)]},
    "leaf2": {"role": "leaf", "asn": 65002, "system": "10.0.0.12", "hosts": [("ethernet-1/3", 10), ("ethernet-1/4", 20)]},
}
# (spine, spine_if, leaf, leaf_if, /31 base) -> spine gets the even address, leaf the odd one
LINKS = [
    ("spine1", "ethernet-1/1", "leaf1", "ethernet-1/1", "10.10.1.0"),
    ("spine1", "ethernet-1/2", "leaf2", "ethernet-1/1", "10.10.1.2"),
    ("spine2", "ethernet-1/1", "leaf1", "ethernet-1/2", "10.10.2.0"),
    ("spine2", "ethernet-1/2", "leaf2", "ethernet-1/2", "10.10.2.2"),
]
VLANS = {10: {"vni": 10010, "gw": "192.168.10.1/24", "vxif": 1},
         20: {"vni": 10020, "gw": "192.168.20.1/24", "vxif": 2}}
L3 = {"vrf": "TENANT-A", "vni": 50001, "rt": "target:50001:50001"}
BFD_US, BFD_MULT = 300000, 3          # SR Linux BFD timers are in microseconds: 300 ms x 3
NI = "set / network-instance default"
BGP = f"{NI} protocols bgp"


def plus_one(ip):
    a, b, c, d = ip.split(".")
    return f"{a}.{b}.{c}.{int(d) + 1}"


def fabric_links(node):
    for spine, sif, leaf, lif, base in LINKS:
        if node == spine:
            yield sif, base, leaf, plus_one(base)
        elif node == leaf:
            yield lif, plus_one(base), spine, base


def stage1(name, n):
    out = []
    for ifname, ip, peer, _ in fabric_links(name):
        out += [
            f"set / interface {ifname} description to-{peer}",
            f"set / interface {ifname} admin-state enable",
            f"set / interface {ifname} mtu 9214",
            f"set / interface {ifname} subinterface 0 ipv4 admin-state enable",
            f"set / interface {ifname} subinterface 0 ipv4 address {ip}/31",
            f"{NI} interface {ifname}.0",
            f"set / bfd subinterface {ifname}.0 admin-state enable",
            f"set / bfd subinterface {ifname}.0 desired-minimum-transmit-interval {BFD_US}",
            f"set / bfd subinterface {ifname}.0 required-minimum-receive {BFD_US}",
            f"set / bfd subinterface {ifname}.0 detection-multiplier {BFD_MULT}",
        ]
    out += [
        "set / interface system0 admin-state enable",
        "set / interface system0 subinterface 0 ipv4 admin-state enable",
        f"set / interface system0 subinterface 0 ipv4 address {n['system']}/32",
        f"{NI} interface system0.0",
        "set / routing-policy prefix-set LOOPBACKS prefix 10.0.0.0/24 mask-length-range 32..32",
        "set / routing-policy policy ACCEPT-ALL default-action policy-result accept",
        "set / routing-policy policy EXPORT-UNDERLAY statement 10 match prefix prefix-set LOOPBACKS",
        "set / routing-policy policy EXPORT-UNDERLAY statement 10 action policy-result accept",
        "set / routing-policy policy EXPORT-UNDERLAY statement 20 match protocol bgp",
        "set / routing-policy policy EXPORT-UNDERLAY statement 20 action policy-result accept",
        "set / routing-policy policy EXPORT-UNDERLAY default-action policy-result reject",
        f"{BGP} admin-state enable",
        f"{BGP} autonomous-system {n['asn']}",
        f"{BGP} router-id {n['system']}",
        f"{BGP} afi-safi ipv4-unicast admin-state enable",
        f"{BGP} afi-safi ipv4-unicast multipath allow-multiple-as true",
        f"{BGP} afi-safi ipv4-unicast multipath ebgp maximum-paths 4",
    ]
    group = "SPINES" if n["role"] == "leaf" else "LEAFS"
    g = f"{BGP} group {group}"
    if n["role"] == "leaf":
        out.append(f"{g} peer-as {SPINE_AS}")
    out += [
        f"{g} export-policy [ EXPORT-UNDERLAY ]",
        f"{g} import-policy [ ACCEPT-ALL ]",
        f"{g} failure-detection enable-bfd true",
        f"{g} afi-safi evpn admin-state disable",
    ]
    for _, _, peer, peer_ip in fabric_links(name):
        out += [f"{BGP} neighbor {peer_ip} peer-group {group}", f"{BGP} neighbor {peer_ip} description {peer}"]
        if n["role"] == "spine":
            out.append(f"{BGP} neighbor {peer_ip} peer-as {NODES[peer]['asn']}")
    return out


def stage2(name, n):
    g = f"{BGP} group EVPN-OVERLAY"
    out = [
        f"{BGP} afi-safi evpn admin-state enable",
        f"{g} peer-as {OVERLAY_AS}",
        f"{g} local-as as-number {OVERLAY_AS}",
        f"{g} afi-safi evpn admin-state enable",
        f"{g} afi-safi ipv4-unicast admin-state disable",
        f"{g} transport local-address {n['system']}",
    ]
    if n["role"] == "spine":
        out += [f"{g} route-reflector client true", f"{g} route-reflector cluster-id {n['system']}"]
    for peer, d in NODES.items():
        if d["role"] != n["role"]:
            out += [f"{BGP} neighbor {d['system']} peer-group EVPN-OVERLAY",
                    f"{BGP} neighbor {d['system']} description {peer}-evpn"]
    return out


def mac_vrf(name, n, vlan, port):
    v = VLANS[vlan]
    mv, vx = f"set / network-instance mac-vrf-{vlan}", f"vxlan1.{v['vxif']}"
    return [
        f"set / interface {port} description to-host-vlan{vlan}",
        f"set / interface {port} admin-state enable",
        f"set / interface {port} subinterface 0 type bridged",
        f"set / interface {port} subinterface 0 admin-state enable",
        f"set / tunnel-interface vxlan1 vxlan-interface {v['vxif']} type bridged",
        f"set / tunnel-interface vxlan1 vxlan-interface {v['vxif']} ingress vni {v['vni']}",
        f"{mv} type mac-vrf",
        f"{mv} admin-state enable",
        f"{mv} interface {port}.0",
        f"{mv} vxlan-interface {vx}",
        f"{mv} protocols bgp-evpn bgp-instance 1 admin-state enable",
        f"{mv} protocols bgp-evpn bgp-instance 1 vxlan-interface {vx}",
        f"{mv} protocols bgp-evpn bgp-instance 1 evi {vlan}",
        f"{mv} protocols bgp-vpn bgp-instance 1 route-distinguisher rd {n['system']}:{v['vni']}",
        f"{mv} protocols bgp-vpn bgp-instance 1 route-target export-rt target:{v['vni']}:{v['vni']}",
        f"{mv} protocols bgp-vpn bgp-instance 1 route-target import-rt target:{v['vni']}:{v['vni']}",
    ]


def stage3(name, n):
    if n["role"] != "leaf":
        return None                    # spines need no change (same as the cEOS lab)
    port, vlan = n["hosts"][0]         # VLAN 10 on Et3 for both leafs
    return mac_vrf(name, n, vlan, port)


def irb(vlan):
    s = f"set / interface irb0 subinterface {vlan}"
    gw = VLANS[vlan]["gw"]
    return [
        f"{s} admin-state enable",
        f"{s} ipv4 admin-state enable",
        f"{s} ipv4 address {gw} anycast-gw true",
        f"{s} ipv4 address {gw} primary",
        f"{s} anycast-gw virtual-router-id 1",
        f"{s} ipv4 arp learn-unsolicited true",
        f"{s} ipv4 arp host-route populate dynamic",
        f"{s} ipv4 arp evpn advertise dynamic",
        f"set / network-instance mac-vrf-{vlan} interface irb0.{vlan}",
    ]


def stage4(name, n):
    if n["role"] != "leaf":
        return None
    out = []
    extra = n["hosts"][1:]             # VLAN 20 on Et4 exists only on leaf2
    for port, vlan in extra:
        out += mac_vrf(name, n, vlan, port)
    out.append("set / interface irb0 admin-state enable")
    vlans = [v for _, v in n["hosts"]]
    for vlan in vlans:
        out += irb(vlan)
    vrf = f"set / network-instance {L3['vrf']}"
    out += [
        f"set / tunnel-interface vxlan1 vxlan-interface {L3['vni']} type routed",
        f"set / tunnel-interface vxlan1 vxlan-interface {L3['vni']} ingress vni {L3['vni']}",
        f"{vrf} type ip-vrf",
        f"{vrf} admin-state enable",
        *[f"{vrf} interface irb0.{vlan}" for vlan in vlans],
        f"{vrf} vxlan-interface vxlan1.{L3['vni']}",
        f"{vrf} protocols bgp-evpn bgp-instance 1 admin-state enable",
        f"{vrf} protocols bgp-evpn bgp-instance 1 vxlan-interface vxlan1.{L3['vni']}",
        f"{vrf} protocols bgp-evpn bgp-instance 1 evi {L3['vni']}",
        f"{vrf} protocols bgp-vpn bgp-instance 1 route-distinguisher rd {n['system']}:{L3['vni']}",
        f"{vrf} protocols bgp-vpn bgp-instance 1 route-target export-rt {L3['rt']}",
        f"{vrf} protocols bgp-vpn bgp-instance 1 route-target import-rt {L3['rt']}",
    ]
    return out


def main():
    here = Path(__file__).parent
    for stage, fn in ((1, stage1), (2, stage2), (3, stage3), (4, stage4)):
        folder = here / f"stage{stage}"
        folder.mkdir(exist_ok=True)
        for name, n in NODES.items():
            target = folder / f"{name}.cfg"
            lines = fn(name, n)
            if lines is None:
                target.unlink(missing_ok=True)
                continue
            target.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
            print(f"wrote {target.relative_to(here)} ({len(lines)} lines)")


if __name__ == "__main__":
    main()
