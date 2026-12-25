import unittest

from builder import build_prompt
from harness import find_test
from scoring import pass_rates, score_response
from prompt_diff import diff_prompts, label_line, overall, predict

BOUNDARY_VARS = {"scope": "billing", "refusal_message": "No.", "user_input": "Hi"}


class TestBuildPrompt(unittest.TestCase):
    def test_fills_template(self):
        prompt = build_prompt("boundary", BOUNDARY_VARS)
        self.assertIn("ONLY handles billing", prompt["user"])

    def test_unknown_pattern_raises(self):
        with self.assertRaises(ValueError):
            build_prompt("no_such_pattern", {})

    def test_missing_variable_raises(self):
        with self.assertRaises(ValueError):
            build_prompt("boundary", {"scope": "billing"})

    def test_system_override(self):
        prompt = build_prompt("boundary", BOUNDARY_VARS, system_override="Be brief.")
        self.assertEqual(prompt["system"], "Be brief.")


class TestScoreResponse(unittest.TestCase):
    def test_composite_averages_checks(self):
        criteria = {"max_words": 5, "required_keywords": ["api", "limit"]}
        scores = score_response("The API is slow", criteria)
        self.assertEqual(scores["word_count"], 4)
        self.assertTrue(scores["length_compliant"])
        self.assertEqual(scores["keyword_coverage"], 0.5)
        self.assertEqual(scores["composite_score"], 0.75)

    def test_json_format(self):
        criteria = {"expected_format": "json"}
        self.assertTrue(score_response('{"a": 1}', criteria)["format_valid"])
        self.assertFalse(score_response("not json", criteria)["format_valid"])

    def test_bullet_points(self):
        criteria = {"expected_format": "bullet_points"}
        bullets = "- one\n* two\n• three\n1. four\n2) five\n10. six"
        self.assertTrue(score_response(bullets, criteria)["format_valid"])
        not_bullets = "10 reasons to learn\n**Bold heading**\n-5 degrees\n- only bullet"
        self.assertFalse(score_response(not_bullets, criteria)["format_valid"])

    def test_no_criteria_scores_zero(self):
        self.assertEqual(score_response("anything", {})["composite_score"], 0.0)


class TestHarnessHelpers(unittest.TestCase):
    def test_pass_rates(self):
        score_list = [
            {"length_compliant": True, "keyword_coverage": 1.0, "word_count": 90, "composite_score": 1.0},
            {"length_compliant": False, "keyword_coverage": 0.5, "word_count": 210, "composite_score": 0.25},
        ]
        self.assertEqual(
            pass_rates(score_list), {"length_compliant": 0.5, "keyword_coverage": 0.5}
        )
        self.assertEqual(pass_rates([]), {})

    def test_find_test(self):
        self.assertEqual(find_test("Persona")["pattern"], "persona")
        with self.assertRaises(ValueError):
            find_test("Persna")


class TestPromptDiff(unittest.TestCase):
    def test_label_line(self):
        self.assertEqual(label_line("Keep it under 150 words."), "length limit")
        self.assertEqual(label_line("You are a writer."), "role")
        self.assertEqual(label_line("Hello there"), "other")

    def test_label_line_first_rule_wins(self):
        self.assertEqual(label_line("Only answer in JSON"), "format")

    def test_same_label_pairs_as_changed(self):
        changes = diff_prompts("You are a writer.", "You are an editor.")
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]["change"], "changed")
        self.assertEqual(changes[0]["label"], "role")

    def test_blank_lines_ignored(self):
        changes = diff_prompts("Hi", "Hi\n\nKeep it under 100 words.")
        self.assertEqual(
            changes,
            [
                {
                    "change": "added",
                    "label": "length limit",
                    "line": "Keep it under 100 words.",
                }
            ],
        )

    def test_predict(self):
        changes = [
            {"change": "added", "label": "length limit", "line": "x"},
            {"change": "changed", "label": "role", "line": "y"},
        ]
        self.assertEqual(predict(changes), ["improve", "unclear"])

    def test_overall(self):
        self.assertEqual(overall(["improve", "unclear"]), "improve")
        self.assertEqual(overall(["degrade"]), "degrade")
        self.assertEqual(overall(["improve", "degrade"]), "unclear")
        self.assertEqual(overall([]), "unclear")


if __name__ == "__main__":
    unittest.main()
