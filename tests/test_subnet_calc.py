import ipaddress
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from subnet_calc import SubnetInfo, parse_requests, prefix_for_hosts, vlsm  # noqa: E402


class InfoTests(unittest.TestCase):
    def test_slash_26(self):
        info = SubnetInfo(ipaddress.IPv4Network("192.168.10.77/26", strict=False)).as_dict()
        self.assertEqual(info["Network address"], "192.168.10.64")
        self.assertEqual(info["Broadcast address"], "192.168.10.127")
        self.assertEqual(info["Wildcard mask"], "0.0.0.63")
        self.assertEqual(info["Usable hosts"], "62")

    def test_slash_31_has_two_usable(self):
        info = SubnetInfo(ipaddress.IPv4Network("10.0.0.0/31"))
        self.assertEqual(info.usable_hosts, 2)


class PrefixTests(unittest.TestCase):
    def test_prefix_for_hosts(self):
        self.assertEqual(prefix_for_hosts(2), 30)
        self.assertEqual(prefix_for_hosts(6), 29)
        self.assertEqual(prefix_for_hosts(7), 28)
        self.assertEqual(prefix_for_hosts(62), 26)
        self.assertEqual(prefix_for_hosts(63), 25)
        self.assertEqual(prefix_for_hosts(254), 24)


class VlsmTests(unittest.TestCase):
    def test_largest_first_and_aligned(self):
        base = ipaddress.IPv4Network("192.168.10.0/24")
        result = vlsm(base, {"LINK": 2, "SALES": 50, "IT": 20})
        self.assertEqual([a.name for a in result], ["SALES", "IT", "LINK"])
        self.assertEqual([str(a.subnet.network) for a in result],
                         ["192.168.10.0/26", "192.168.10.64/27", "192.168.10.96/30"])

    def test_no_overlap(self):
        base = ipaddress.IPv4Network("10.0.0.0/22")
        result = vlsm(base, {"A": 300, "B": 120, "C": 60, "D": 25, "E": 2, "F": 2})
        nets = [a.subnet.network for a in result]
        for i, first in enumerate(nets):
            self.assertTrue(first.subnet_of(base))
            for second in nets[i + 1:]:
                self.assertFalse(first.overlaps(second))

    def test_not_enough_space(self):
        with self.assertRaises(ValueError):
            vlsm(ipaddress.IPv4Network("192.168.10.0/26"), {"A": 60, "B": 10})

    def test_use_31(self):
        result = vlsm(ipaddress.IPv4Network("10.0.0.0/29"), {"L1": 2, "L2": 2}, use_31=True)
        self.assertEqual([str(a.subnet.network) for a in result], ["10.0.0.0/31", "10.0.0.2/31"])


class ParseTests(unittest.TestCase):
    def test_bad_input(self):
        with self.assertRaises(ValueError):
            parse_requests(["SALES50"])
        with self.assertRaises(ValueError):
            parse_requests(["A=1", "A=2"])


if __name__ == "__main__":
    unittest.main()
