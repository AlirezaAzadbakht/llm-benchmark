import unittest
from inventory.pricing import total
from inventory.stock import Inventory


class T(unittest.TestCase):
    def test_separate_inventories(self):
        Inventory().add("bolt", 5)
        self.assertEqual(Inventory().items, {})

    def test_remove(self):
        inv = Inventory({"nut": 3})
        inv.remove("nut", 3)
        self.assertEqual(inv.items["nut"], 0)
        with self.assertRaises(ValueError):
            inv.remove("nut", 1)

    def test_low_stock(self):
        self.assertEqual(Inventory({"a": 2, "b": 5, "c": 9}).low_stock(5), ["a", "b"])

    def test_coupon_before_tax(self):
        self.assertEqual(total([("a", 2), ("b", 1)], {"a": 30, "b": 40}, coupon=10, tax_pct=8), 97.2)

    def test_round_half_up(self):
        self.assertEqual(total([("a", 1)], {"a": 0.125}), 0.13)
        self.assertEqual(total([("a", 1)], {"a": 2.675}), 2.68)


if __name__ == "__main__":
    unittest.main()
