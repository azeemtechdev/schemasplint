"""
Pluggable business-rule guardrails for SchemaSplint.
"""

from abc import ABC, abstractmethod
from typing import Any, Optional
from pydantic import BaseModel

from schemasplint.models import ErrorType, FieldError


class GuardrailRule(ABC):
    """Abstract base class for custom business-rule guardrails."""

    @abstractmethod
    def check(self, data: Any) -> list[FieldError]:
        """Check data against the rule and return a list of FieldErrors for any violations."""
        pass


class OverlapRule(GuardrailRule):
    """Rule to verify that time-based items in a list do not have overlapping time ranges."""

    def __init__(
        self,
        items_field: str,
        start_field: str = "start_time",
        end_field: str = "end_time",
    ) -> None:
        """Initialize OverlapRule.

        Args:
            items_field: Name of the list field in the dataset.
            start_field: Field name for start time within each list item.
            end_field: Field name for end time within each list item.
        """
        self.items_field = items_field
        self.start_field = start_field
        self.end_field = end_field

    def check(self, data: Any) -> list[FieldError]:
        """Check for overlapping time ranges among list items."""
        violations: list[FieldError] = []
        dict_data = data.model_dump() if isinstance(data, BaseModel) else data
        if not isinstance(dict_data, dict):
            return violations

        items = dict_data.get(self.items_field, [])
        if not isinstance(items, list) or len(items) <= 1:
            return violations

        parsed_items = []
        for idx, item in enumerate(items):
            item_dict = item.model_dump() if isinstance(item, BaseModel) else item
            if not isinstance(item_dict, dict):
                continue

            start_val = item_dict.get(self.start_field)
            end_val = item_dict.get(self.end_field)
            if start_val is None or end_val is None:
                continue

            start_min = self._to_minutes(start_val)
            end_min = self._to_minutes(end_val)
            if start_min is not None and end_min is not None:
                parsed_items.append((idx, start_min, end_min))

        for i in range(len(parsed_items)):
            idx1, s1, e1 = parsed_items[i]
            for j in range(i + 1, len(parsed_items)):
                idx2, s2, e2 = parsed_items[j]
                # Two ranges overlap if max(start1, start2) < min(end1, end2)
                if max(s1, s2) < min(e1, e2):
                    violations.append(
                        FieldError(
                            error_type=ErrorType.BUSINESS_RULE_VIOLATION,
                            field=f"{self.items_field}[{idx1}] and {self.items_field}[{idx2}]",
                            message=(
                                f"Time slot overlap detected between item {idx1} "
                                f"and item {idx2}."
                            ),
                            provided_value={
                                "item1_index": idx1,
                                "item2_index": idx2,
                            },
                        )
                    )

        return violations

    def _to_minutes(self, val: Any) -> Optional[float]:
        """Convert 'HH:MM' string or number into numeric minutes."""
        if isinstance(val, (int, float)):
            return float(val)
        if isinstance(val, str) and ":" in val:
            parts = val.split(":")
            if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                return int(parts[0]) * 60 + int(parts[1])
        return None


class RangeRule(GuardrailRule):
    """Rule to verify that a numeric field falls within min_value and max_value bounds."""

    def __init__(
        self,
        field: str,
        min_value: Optional[float] = None,
        max_value: Optional[float] = None,
    ) -> None:
        """Initialize RangeRule.

        Args:
            field: The field path to check.
            min_value: Minimum allowed value (inclusive).
            max_value: Maximum allowed value (inclusive).
        """
        self.field = field
        self.min_value = min_value
        self.max_value = max_value

    def check(self, data: Any) -> list[FieldError]:
        """Check if numeric field is within specified bounds."""
        violations: list[FieldError] = []
        dict_data = data.model_dump() if isinstance(data, BaseModel) else data
        if not isinstance(dict_data, dict):
            return violations

        val = dict_data.get(self.field)
        if val is None or not isinstance(val, (int, float)):
            return violations

        if self.min_value is not None and val < self.min_value:
            violations.append(
                FieldError(
                    error_type=ErrorType.BUSINESS_RULE_VIOLATION,
                    field=self.field,
                    message=f"Value {val} is below minimum allowed bound of {self.min_value}",
                    provided_value=val,
                )
            )

        if self.max_value is not None and val > self.max_value:
            violations.append(
                FieldError(
                    error_type=ErrorType.BUSINESS_RULE_VIOLATION,
                    field=self.field,
                    message=f"Value {val} exceeds maximum allowed bound of {self.max_value}",
                    provided_value=val,
                )
            )

        return violations
