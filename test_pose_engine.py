import copy
import unittest
from make_config import defaults
from pose_engine import PoseMatcher, group_distance, mirrored, normalize


class PoseEngineTests(unittest.TestCase):
    def setUp(self):
        self.config = defaults()
        self.people = copy.deepcopy(self.config["presets"][0]["template"])

    def test_each_template_maps_to_frequency(self):
        for index, preset in enumerate(self.config["presets"]):
            matcher = PoseMatcher(self.config)
            matcher.update(preset["template"], 0)
            result = matcher.update(preset["template"], .7)
            self.assertEqual(result["active"], index)
            self.assertEqual(result["frequency"], preset["frequency"])

    def test_translation_scale_and_person_order(self):
        transformed = copy.deepcopy(self.people[::-1])
        for person in transformed:
            for point in person:
                point[0] = point[0] * 1.8 + 50
                point[1] = point[1] * 1.8 + 120
        self.assertAlmostEqual(group_distance(normalize(transformed), normalize(self.people)), 0)

    def test_mirror(self):
        current = normalize(self.config["presets"][1]["template"])
        self.assertAlmostEqual(group_distance(mirrored(current), current), 0)

    def test_wrong_person_breaks_match(self):
        wrong = copy.deepcopy(self.people)
        for part in (3, 4, 6, 7):
            wrong[1][part][1] += 300
        self.assertGreater(group_distance(normalize(wrong), normalize(self.people)), .48)

    def test_low_confidence_rejected(self):
        for person in self.people:
            for point in person:
                point[2] = .1
        self.assertEqual(PoseMatcher(self.config).update(self.people, 0)["people_count"], 0)

    def test_nonfinite_rejected(self):
        for person in self.people:
            person[2][0] = float("nan")
        self.assertEqual(PoseMatcher(self.config).update(self.people, 0)["people_count"], 0)

    def test_wrong_count(self):
        matcher = PoseMatcher(self.config)
        matcher.update(self.people[:1], 0)
        self.assertIsNone(matcher.update(self.people[:1], .7)["frequency"])

    def test_hold_and_missing_people(self):
        matcher = PoseMatcher(self.config)
        self.assertIsNone(matcher.update(self.people, 0)["frequency"])
        self.assertIsNone(matcher.update(self.people, .4)["frequency"])
        self.assertEqual(matcher.update(self.people, .7)["frequency"], 220)
        self.assertIsNone(matcher.update([], .8)["frequency"])
        self.assertIsNone(matcher.update(self.people, .9)["frequency"])

    def test_long_frame_gap_requires_hold(self):
        matcher = PoseMatcher(self.config)
        matcher.update(self.people, 0)
        matcher.update(self.people, .7)
        self.assertIsNone(matcher.update(self.people, 3)["frequency"])
        self.assertEqual(matcher.update(self.people, 3.7)["frequency"], 220)

    def test_ambiguous_templates_rejected(self):
        self.config["presets"][1]["template"] = copy.deepcopy(self.people)
        matcher = PoseMatcher(self.config)
        matcher.update(self.people, 0)
        self.assertIsNone(matcher.update(self.people, .7)["frequency"])


if __name__ == "__main__":
    unittest.main()
