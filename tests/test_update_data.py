import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "update_data.py"
SPEC = importlib.util.spec_from_file_location("update_data", MODULE_PATH)
update_data = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(update_data)


class NormalizeStandingsTests(unittest.TestCase):
    def test_extracts_club_table_stats(self):
        rows = update_data.normalize_standings({
            "standings": [[{
                "rank": 1,
                "team": {"id": 7, "name": "North FC", "logo": "https://example.test/7.png"},
                "all": {
                    "played": 10, "win": 8, "draw": 1, "lose": 1,
                    "goals": {"for": 24, "against": 8}
                },
                "goalsDiff": 16, "points": 25, "form": "WWDWL"
            }]]
        })
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["team"], "North FC")
        self.assertEqual(rows[0]["goal_difference"], 16)
        self.assertEqual(rows[0]["goals_for"], 24)

    def test_empty_standings_are_supported(self):
        self.assertEqual(update_data.normalize_standings({}), [])


class NormalizePlayerTests(unittest.TestCase):
    def test_extracts_player_comparison_fields(self):
        player = update_data.normalize_player({
            "player": {"id": 12, "name": "Alex Forward", "photo": "https://example.test/12.png"},
            "statistics": [{
                "team": {"name": "North FC"},
                "games": {"appearences": 9, "rating": "7.4"},
                "goals": {"total": 6, "assists": 2}
            }]
        }, "Premier League")
        self.assertEqual(player["name"], "Alex Forward")
        self.assertEqual(player["goals"], 6)
        self.assertEqual(player["assists"], 2)
        self.assertEqual(player["appearances"], 9)


if __name__ == "__main__":
    unittest.main()
