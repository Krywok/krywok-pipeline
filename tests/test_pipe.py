import unittest

from pipeline import Condition, Item, Match, Pipe, Transform


def validate_code(value):
    return Pipe(
        value=value,
        type=str,
        setup={Transform.Strip: None},
        conditions={Condition.ExactLength: 3},
        matches={Match.Regex.FullMatch: "[A-Z]+"},
        transform={Transform.Lowercase: None}
    ).run()


class PipeTests(unittest.TestCase):
    def test_setup_precedes_validation_and_transform_follows_it(self):
        result = validate_code("  ABC  ")
        self.assertEqual(result.value, "abc")
        self.assertEqual(result.condition_errors, [])
        self.assertEqual(result.match_errors, [])

    def test_type_failure_skips_string_setup(self):
        result = validate_code(123)
        self.assertEqual(result.value, 123)
        self.assertEqual(result.condition_errors[0]["id"], "value_type")
        self.assertEqual(result.match_errors, [])

    def test_condition_failure_skips_match_and_transform(self):
        result = validate_code("  A!  ")
        self.assertEqual(result.value, "A!")
        self.assertEqual(result.condition_errors[0]["id"], "exact_length")
        self.assertEqual(result.match_errors, [])

    def test_match_failure_skips_transform(self):
        result = validate_code("  A!B  ")
        self.assertEqual(result.value, "A!B")
        self.assertEqual(result.condition_errors, [])
        self.assertEqual(result.match_errors[0]["id"], "full_match")

    def test_optional_empty_values_skip_the_type_check(self):
        for value in (None, "", 0, False, []):
            with self.subTest(value=value):
                result = Pipe(value=value, type=str, optional=True).run()
                self.assertIsNone(result.value)
                self.assertEqual(result.condition_errors, [])
                self.assertEqual(result.match_errors, [])

    def test_item_errors_keep_original_indices(self):
        result = Pipe(
            value=[2, -1, 0, -5],
            type=list,
            conditions={Item(Condition.MinNumber): 0}
        ).run()
        errors, = result.condition_errors
        self.assertEqual(set(errors), {1, 3})
        self.assertEqual(errors[1]["value"], -1)
        self.assertEqual(errors[3]["value"], -5)
