"""
Unit tests for GuardrailRule implementations (OverlapRule and RangeRule).
"""

from pydantic import BaseModel
from schemasplint import ErrorType, Guard, OverlapRule, RangeRule


class ScheduleItem(BaseModel):
    label: str
    start_time: str
    end_time: str


class ScheduleSchema(BaseModel):
    user_id: int
    score: float
    tasks: list[ScheduleItem]


def test_overlap_rule_detects_overlap():
    """Verify OverlapRule detects overlapping time intervals."""
    rule = OverlapRule(items_field="tasks")
    data = {
        "user_id": 1,
        "score": 85.0,
        "tasks": [
            {"label": "Task A", "start_time": "09:00", "end_time": "10:30"},
            {"label": "Task B", "start_time": "10:00", "end_time": "11:30"},
        ],
    }

    violations = rule.check(data)
    assert len(violations) == 1
    assert violations[0].error_type == ErrorType.BUSINESS_RULE_VIOLATION


def test_overlap_rule_exact_boundary_pass():
    """Verify back-to-back tasks (exact boundary match) pass without overlap."""
    rule = OverlapRule(items_field="tasks")
    data = {
        "user_id": 1,
        "score": 85.0,
        "tasks": [
            {"label": "Task A", "start_time": "09:00", "end_time": "10:00"},
            {"label": "Task B", "start_time": "10:00", "end_time": "11:00"},
        ],
    }

    violations = rule.check(data)
    assert len(violations) == 0


def test_overlap_rule_empty_and_single_item():
    """Verify empty task list or single item list produces no violations."""
    rule = OverlapRule(items_field="tasks")
    assert len(rule.check({"tasks": []})) == 0
    assert (
        len(
            rule.check(
                {
                    "tasks": [
                        {"label": "Single", "start_time": "09:00", "end_time": "10:00"}
                    ]
                }
            )
        )
        == 0
    )


def test_range_rule_bounds():
    """Verify RangeRule validates min and max bounds including exact boundary values."""
    rule = RangeRule(field="score", min_value=0.0, max_value=100.0)

    # Valid in-range and exact boundaries
    assert len(rule.check({"score": 50.0})) == 0
    assert len(rule.check({"score": 0.0})) == 0
    assert len(rule.check({"score": 100.0})) == 0

    # Below min
    violations_low = rule.check({"score": -5.0})
    assert len(violations_low) == 1
    assert violations_low[0].error_type == ErrorType.BUSINESS_RULE_VIOLATION

    # Above max
    violations_high = rule.check({"score": 105.0})
    assert len(violations_high) == 1
    assert violations_high[0].error_type == ErrorType.BUSINESS_RULE_VIOLATION


def test_guard_with_rules_integration():
    """Verify Guard integrates business rules and reports violations."""
    guard = Guard(
        schema=ScheduleSchema,
        rules=[
            OverlapRule(items_field="tasks"),
            RangeRule(field="score", min_value=0.0, max_value=100.0),
        ],
    )

    invalid_data = {
        "user_id": 10,
        "score": 150.0,  # exceeds max_value
        "tasks": [
            {"label": "Meeting 1", "start_time": "13:00", "end_time": "14:30"},
            {"label": "Meeting 2", "start_time": "14:00", "end_time": "15:00"},  # overlaps
        ],
    }

    result = guard.validate(invalid_data)

    assert result.success is False
    assert result.parsed_data is None
    assert len(result.errors) == 2
    for err in result.errors:
        assert err.error_type == ErrorType.BUSINESS_RULE_VIOLATION
