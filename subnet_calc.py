#!/usr/bin/env python3
"""Subnet and VLSM calculator for IPv4.

Two commands:

  info  192.168.10.0/26             details of one subnet
  vlsm  192.168.10.0/24 SALES=50 IT=20 MGMT=10 LINK=2
                                    split a network into right-sized subnets

Only the Python standard library is used (the ipaddress module).
"""

from __future__ import annotations

import argparse
import ipaddress
import sys
from dataclasses import dataclass


@dataclass
class SubnetInfo:
    network: ipaddress.IPv4Network

    @property
    def usable_hosts(self) -> int:
        # /31 links (RFC 3021) and /32 host routes have no network or broadcast address.
        if self.network.prefixlen >= 31:
            return self.network.num_addresses
        return self.network.num_addresses - 2

    @property
    def first_host(self) -> ipaddress.IPv4Address:
        if self.network.prefixlen >= 31:
            return self.network.network_address
        return self.network.network_address + 1

    @property
    def last_host(self) -> ipaddress.IPv4Address:
        if self.network.prefixlen >= 31:
            return self.network.broadcast_address
        return self.network.broadcast_address - 1

    @property
    def wildcard(self) -> ipaddress.IPv4Address:
        # The wildcard mask is the inverse of the subnet mask. Cisco ACLs and OSPF use it.
        return self.network.hostmask

    def as_dict(self) -> dict[str, str]:
        n = self.network
        return {
            "Network address": str(n.network_address),
            "Prefix": f"/{n.prefixlen}",
            "Subnet mask": str(n.netmask),
            "Wildcard mask": str(self.wildcard),
            "Broadcast address": str(n.broadcast_address) if n.prefixlen < 31 else "none",
            "First usable host": str(self.first_host),
            "Last usable host": str(self.last_host),
            "Usable hosts": str(self.usable_hosts),
            "Total addresses": str(n.num_addresses),
            "Private (RFC 1918)": "yes" if n.is_private else "no",
            "Binary mask": ".".join(f"{int(octet):08b}" for octet in str(n.netmask).split(".")),
        }


def prefix_for_hosts(hosts: int) -> int:
    """Smallest prefix whose subnet holds `hosts` usable addresses."""
    if hosts < 1:
        raise ValueError("a subnet needs at least 1 host")
    if hosts == 1:
        return 32
    if hosts == 2:
        # Point-to-point links. /30 is what most CCNA labs use; see --use-31.
        return 30
    host_bits = 2
    while (2 ** host_bits) - 2 < hosts:
        host_bits += 1
    if host_bits > 30:
        raise ValueError(f"{hosts} hosts do not fit in any IPv4 subnet")
    return 32 - host_bits


@dataclass
class Allocation:
    name: str
    needed: int
    subnet: SubnetInfo


def vlsm(base: ipaddress.IPv4Network, requests: dict[str, int], use_31: bool = False) -> list[Allocation]:
    """Variable Length Subnet Masking.

    Sort the requests from largest to smallest and give each one the next
    free block of the right size. Largest first keeps every block aligned on
    its own boundary, so nothing is wasted between subnets.
    """
    ordered = sorted(requests.items(), key=lambda item: item[1], reverse=True)
    next_free = int(base.network_address)
    end = int(base.broadcast_address)
    allocations: list[Allocation] = []

    for name, hosts in ordered:
        prefix = 31 if (use_31 and hosts == 2) else prefix_for_hosts(hosts)
        size = 2 ** (32 - prefix)
        # Move up to the next multiple of the block size so the subnet is valid.
        if next_free % size:
            next_free += size - (next_free % size)
        if next_free + size - 1 > end:
            raise ValueError(
                f"Not enough space in {base} for {name} ({hosts} hosts, needs a /{prefix})"
            )
        subnet = ipaddress.IPv4Network((next_free, prefix))
        allocations.append(Allocation(name, hosts, SubnetInfo(subnet)))
        next_free += size

    return allocations


def parse_requests(items: list[str]) -> dict[str, int]:
    requests: dict[str, int] = {}
    for item in items:
        name, sep, count = item.partition("=")
        if not sep or not count.isdigit():
            raise ValueError(f"'{item}' should look like NAME=HOSTS, for example SALES=50")
        if name in requests:
            raise ValueError(f"'{name}' is listed twice")
        requests[name] = int(count)
    return requests


def print_info(network: ipaddress.IPv4Network) -> None:
    for label, value in SubnetInfo(network).as_dict().items():
        print(f"{label:<20}{value}")


def print_vlsm(base: ipaddress.IPv4Network, allocations: list[Allocation]) -> None:
    header = f"{'Name':<12}{'Needed':>7}{'Usable':>8}  {'Subnet':<19}{'Mask':<17}{'Gateway (1st)':<16}{'Broadcast'}"
    print(header)
    print("-" * len(header))
    used = 0
    for a in allocations:
        s = a.subnet
        broadcast = str(s.network.broadcast_address) if s.network.prefixlen < 31 else "-"
        print(
            f"{a.name:<12}{a.needed:>7}{s.usable_hosts:>8}  {str(s.network):<19}"
            f"{str(s.network.netmask):<17}{str(s.first_host):<16}{broadcast}"
        )
        used += s.network.num_addresses
    print()
    print(f"Used {used} of {base.num_addresses} addresses in {base}; {base.num_addresses - used} left.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="IPv4 subnet and VLSM calculator")
    sub = parser.add_subparsers(dest="command", required=True)

    info = sub.add_parser("info", help="show details of one subnet")
    info.add_argument("network", help="for example 192.168.10.0/26 or 10.1.1.77 255.255.255.0")
    info.add_argument("mask", nargs="?", help="dotted mask, if not given as /prefix")

    plan = sub.add_parser("vlsm", help="split a network into subnets by host count")
    plan.add_argument("network", help="the block to split, for example 192.168.10.0/24")
    plan.add_argument("requests", nargs="+", help="NAME=HOSTS pairs, for example SALES=50 IT=20 LINK=2")
    plan.add_argument("--use-31", action="store_true", help="use /31 instead of /30 for 2-host links")

    args = parser.parse_args(argv)
    try:
        if args.command == "info":
            text = f"{args.network}/{args.mask}" if args.mask else args.network
            # strict=False lets you type any host address, like 10.1.1.77/24.
            print_info(ipaddress.IPv4Network(text, strict=False))
        else:
            base = ipaddress.IPv4Network(args.network, strict=False)
            print_vlsm(base, vlsm(base, parse_requests(args.requests), args.use_31))
    except ValueError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
