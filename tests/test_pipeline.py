import unittest

from pipeline import (Battery, Condition, Context, Pipeline, PipelineException,
                      Transform)


class PipelineTests(unittest.TestCase):
    def test_failed_run_does_not_leak_into_the_next_result(self):
        pages = Pipeline(
            limit=Battery.use_limit(max_number=25).sink(),
            offset=Battery.use_offset().sink()
        )
        failed = pages.run({"limit": 26, "offset": -1})
        self.assertIsNone(failed.processed_data)
        self.assertEqual(set(failed.errors), {"limit", "offset"})

        valid = pages.run({"limit": 25, "offset": 0})
        self.assertIsNone(valid.errors)
        self.assertEqual(valid.processed_data, {"limit": 25, "offset": 0})
        self.assertEqual(set(failed.errors), {"limit", "offset"})

    def test_field_comparison_reads_the_current_input(self):
        form = Pipeline(
            confirm={
                "type": str,
                "conditions": {Context(Condition.MatchesField): "label"}
            }
        )
        good = form.run({"label": "one", "confirm": "one"})
        self.assertEqual(good.processed_data, {"confirm": "one"})
        bad = form.run({"label": "two", "confirm": "one"})
        self.assertEqual(bad.errors["confirm"][0]["id"], "matches_field")

    def test_nested_errors_identify_the_inner_field(self):
        limits = Pipeline(count=Battery.use_limit().sink())
        request = Pipeline(
            page={"type": dict, "conditions": {Condition.Pipeline: limits}}
        )
        result = request.run({"page": {"count": 0}})
        self.assertIsNone(result.processed_data)
        self.assertEqual(result.errors["page"][0]["count"][0]["id"], "min_number")

    def test_teardown_runs_before_error_handling(self):
        events = []
        form = Pipeline(
            pre_hook=lambda hook: events.append(("pre", hook.is_valid)),
            post_hook=lambda hook: events.append(("post", hook.is_valid)),
            teardown=lambda pipeline: events.append("teardown"),
            handle_errors=lambda errors: events.append(set(errors)),
            count={"type": int}
        )
        form.run({"count": "bad"})
        self.assertEqual(
            events, [("pre", None), ("post", False), "teardown", {"count"}]
        )

    def test_decorator_only_calls_the_function_with_valid_data(self):
        calls = []

        @Pipeline(name={"type": str, "transform": {Transform.Strip: None}})
        def greet(name, greeting):
            calls.append(name)
            return f"{greeting}, {name}"

        with self.assertRaises(PipelineException):
            greet(name=42, greeting="Hi")
        self.assertEqual(greet(name="  Ada  ", greeting="Hi"), "Hi, Ada")
        self.assertEqual(calls, ["Ada"])

    def test_battery_override_does_not_change_the_original(self):
        limit = Battery.use_limit()
        form = Pipeline(optional=limit.sink(optional=True), required=limit.sink())
        result = form.run({})
        self.assertEqual(set(result.errors), {"required"})
        self.assertEqual(
            form.run({"required": 1}).processed_data,
            {"required": 1, "optional": None}
        )
