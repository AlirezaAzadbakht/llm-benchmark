import unittest
from calc import average, median, word_count


class T(unittest.TestCase):
    def test_average(self):
        self.assertEqual(average([2, 4, 6]), 4)

    def test_median_odd(self):
        self.assertEqual(median([3, 1, 2]), 2)

    def test_median_even(self):
        self.assertEqual(median([4, 1, 3, 2]), 2.5)

    def test_word_count(self):
        self.assertEqual(word_count("  hello   big world "), 3)


if __name__ == "__main__":
    unittest.main()
