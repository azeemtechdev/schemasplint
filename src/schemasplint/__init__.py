"""
SchemaSplint - A Python library to validate and auto-repair JSON output from LLMs.
"""

from schemasplint.logger import Logger
from schemasplint.models import ErrorType, FieldError, ValidationResult
from schemasplint.repair import RepairResult, repair
from schemasplint.rules import GuardrailRule, OverlapRule, RangeRule
from schemasplint.validator import Guard

__version__ = "0.1.0"

__all__ = [
    "ErrorType",
    "FieldError",
    "ValidationResult",
    "GuardrailRule",
    "OverlapRule",
    "RangeRule",
    "Guard",
    "repair",
    "RepairResult",
    "Logger",
]
