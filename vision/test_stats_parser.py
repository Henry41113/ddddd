import unittest

from stats_parser import looks_like_stats_screen, parse_cash, parse_line, parse_lines


class StatsParserTest(unittest.TestCase):
    def test_money_percent_fraction_time(self):
        self.assertEqual(parse_line("TOTAL EARNED ........ $1,284,300"), ("Total Earned", "$1,284,300"))
        self.assertEqual(parse_line("STORY COMPLETION 23.6%"), ("Story Completion", "23.6%"))
        self.assertEqual(parse_line("STANDOUT VEHICLES FOUND 47 / 281"), ("Standout Vehicles Found", "47 / 281"))
        self.assertEqual(parse_line("TIME PLAYED AS LUCIA 18h 36m"), ("Time Played As Lucia", "18h 36m"))
        self.assertEqual(parse_line("Véhicules volés 312"), ("Véhicules volés", "312"))

    def test_rejects_noise(self):
        self.assertIsNone(parse_line("12"))
        self.assertIsNone(parse_line("GENERAL"))
        self.assertIsNone(parse_line("$ 100"))

    def test_screen_detection(self):
        text = "PROGRESS / STATS\nTOTAL EARNED $10\nTOTAL SPENT $5\nTIMES BUSTED 2"
        self.assertTrue(looks_like_stats_screen(text))
        self.assertEqual(len(parse_lines(text.splitlines())), 3)
        self.assertFalse(looks_like_stats_screen("$184,835"))

    def test_cash(self):
        self.assertEqual(parse_cash("$184,835"), 184835)
        self.assertEqual(parse_cash("S 1O4,000\n"), 104000)
        self.assertEqual(parse_cash("-$1,000"), -1000)
        self.assertIsNone(parse_cash("abc"))


if __name__ == "__main__":
    unittest.main()
