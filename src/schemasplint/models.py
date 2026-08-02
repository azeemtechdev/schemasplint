"""
Data structures for validation results and error types.
"""

from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel


class ErrorType(str, Enum):
    """Categories of validation errors."""

    MISSING_FIELD = "MissingField"
    TYPE_MISMATCH = "TypeMismatch"
    MALFORMED_JSON = "MalformedJSON"
    BUSINESS_RULE_VIOLATION = "BusinessRuleViolation"


class FieldError(BaseModel):
    """Detailed information about a single validation failure."""

    error_type: ErrorType
    field: str
    message: str
    provided_value: Optional[Any] = None


class ValidationResult(BaseModel):
    """Outcome of validating raw output against a schema and business rules."""

    success: bool
    errors: list[FieldError]
    raw_input: Any
    parsed_data: Optional[Any] = None
    repaired: bool = False
    repair_changes: list[str] = []
