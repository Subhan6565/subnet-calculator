# Subnet and VLSM Calculator

A command-line IPv4 calculator for network engineers and CCNA students. It does two jobs:

1. **`info`** shows everything about one subnet: network and broadcast address, usable host range, subnet mask, **wildcard mask** (for Cisco ACLs and OSPF), host count and the mask in binary.
2. **`vlsm`** takes an address block and a list of departments with host counts, and splits the block into right-sized subnets with no gaps or overlaps (Variable Length Subnet Masking).

No third-party packages are needed, only Python 3.9 or newer.

## How to run it

```bash
git clone https://github.com/Subhan6565/subnet-calculator.git
cd subnet-calculator

python3 subnet_calc.py info 192.168.10.77/26
python3 subnet_calc.py info 10.1.1.5 255.255.255.252

python3 subnet_calc.py vlsm 192.168.10.0/24 SALES=50 IT=20 MGMT=10 SERVERS=6 R1-R2=2
```

## Example: one subnet

```
$ python3 subnet_calc.py info 192.168.10.77/26
Network address     192.168.10.64
Prefix              /26
Subnet mask         255.255.255.192
Wildcard mask       0.0.0.63
Broadcast address   192.168.10.127
First usable host   192.168.10.65
Last usable host    192.168.10.126
Usable hosts        62
Total addresses     64
Private (RFC 1918)  yes
Binary mask         11111111.11111111.11111111.11000000
```

Any address inside the subnet works as input. The tool finds the network it belongs to.

## Example: VLSM plan for a small office

```
$ python3 subnet_calc.py vlsm 192.168.10.0/24 SALES=50 IT=20 MGMT=10 SERVERS=6 R1-R2=2
Name         Needed  Usable  Subnet             Mask             Gateway (1st)   Broadcast
------------------------------------------------------------------------------------------
SALES            50      62  192.168.10.0/26    255.255.255.192  192.168.10.1    192.168.10.63
IT               20      30  192.168.10.64/27   255.255.255.224  192.168.10.65   192.168.10.95
MGMT             10      14  192.168.10.96/28   255.255.255.240  192.168.10.97   192.168.10.111
SERVERS           6       6  192.168.10.112/29  255.255.255.248  192.168.10.113  192.168.10.119
R1-R2             2       2  192.168.10.120/30  255.255.255.252  192.168.10.121  192.168.10.123

Used 124 of 256 addresses in 192.168.10.0/24; 132 left.
```

Use `--use-31` to give point-to-point links a /31 (RFC 3021) instead of a /30.

## How it works

- **Host count to prefix.** A subnet with *h* host bits has 2^h − 2 usable addresses (one is the network address, one is the broadcast). The tool finds the smallest *h* that fits, so 50 hosts need 6 host bits (62 usable), which is a /26.
- **Largest first.** VLSM gives out the biggest subnets first. Every block then starts on a boundary that is a multiple of its own size, so nothing is wasted between subnets.
- **Alignment check.** Before placing a block, the tool moves the start up to the next multiple of the block size. That guarantees each subnet is valid.
- **Wildcard mask.** This is the subnet mask inverted (`255.255.255.192` becomes `0.0.0.63`). Cisco IOS uses it in ACLs and in OSPF `network` statements.

The math uses Python's built-in `ipaddress` module, and the tests check that VLSM results never overlap and always stay inside the parent block.

## Running the tests

```bash
python3 -m unittest discover -s tests -v
```

## Concepts covered

- IPv4 subnetting and VLSM (CCNA topic 1.6)
- Subnet masks, prefix lengths and wildcard masks
- /30 and /31 point-to-point links
- Address planning for a real network before configuring devices

## License

MIT, see [LICENSE](LICENSE).
