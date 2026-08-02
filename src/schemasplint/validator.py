"""
Core validator for JSON and dict outputs against Pydantic schemas.
"""

import json
import time
from typing import Any, Optional, Union
from pydantic import BaseModel, ValidationError

from schemasplint.models import ErrorType, FieldError, ValidationResult
from schemasplint.repair import repair


class Guard:
    """Validates raw JSON or dictionaries against a Pydantic schema."""

    def __init__(
        self,
        schema: type[BaseModel],
        rules: Optional[list[Any]] = None,
        logger: Optional[Any] = None,
    ) -> None:
        """Initialize the Guard with a Pydantic schema, optional rules, and optional logger.

        Args:
            schema: The Pydantic model class to validate against.
            rules: Pluggable business rule objects.
            logger: Logger instance to log validation metrics to SQLite.
        """
        self.schema = schema
        self.rules = rules or []
        self.logger = logger

    def validate(
        self,
        raw_output: Union[str, dict[str, Any]],
        auto_repair: bool = False,
    ) -> ValidationResult:
        """Validate input string or dictionary against the schema.

        Args:
            raw_output: JSON string or dictionary from LLM or external source.
            auto_repair: Whether to attempt deterministic JSON repair before validation.

        Returns:
            ValidationResult containing success flag, errors, raw input, and parsed data.
        """
        start_time = time.perf_counter()

        input_to_validate = raw_output
        repaired_flag = False
        repair_changes: list[str] = []

        if auto_repair:
            repair_res = repair(raw_output, schema=self.schema)
            input_to_validate = repair_res.repaired_output
            repaired_flag = repair_res.repaired
            repair_changes = repair_res.changes

        parsed_json, parse_error = self._parse_input(input_to_validate)
        if parse_error:
            result = ValidationResult(
                success=False,
                errors=[parse_error],
                raw_input=raw_output,
                parsed_data=None,
                repaired=repaired_flag,
                repair_changes=repair_changes,
            )
            self._log_if_enabled(result, start_time)
            return result

        result = self._validate_schema(parsed_json, raw_output)
        result.repaired = repaired_flag
        result.repair_changes = repair_changes
        self._log_if_enabled(result, start_time)
        return result

    def _log_if_enabled(self, result: ValidationResult, start_time: float) -> None:
        """Log the validation attempt if a logger is configured."""
        if not self.logger:
            return
        duration_ms = (time.perf_counter() - start_time) * 1000.0
        error_types = [err.error_type.value for err in result.errors]
        self.logger.log_attempt(
            schema_name=self.schema.__name__,
            success=result.success,
            error_types=error_types,
            repaired=result.repaired,
            duration_ms=duration_ms,
        )

    def _parse_input(
        self, raw_output: Union[str, dict[str, Any]]
    ) -> tuple[Optional[dict[str, Any]], Optional[FieldError]]:
        """Safely parse input string to dictionary or pass through dictionary."""
        if isinstance(raw_output, dict):
            return raw_output, None

        if not isinstance(raw_output, str):
            error = FieldError(
                error_type=ErrorType.MALFORMED_JSON,
                field="root",
                message=f"Input must be a JSON string or dict, got {type(raw_output).__name__}",
                provided_value=raw_output,
            )
            return None, error

        try:
            parsed = json.loads(raw_output)
            if not isinstance(parsed, dict):
                error = FieldError(
                    error_type=ErrorType.MALFORMED_JSON,
                    field="root",
                    message=f"Expected JSON object (dict), got {type(parsed).__name__}",
                    provided_value=parsed,
                )
                return None, error
            return parsed, None
        except json.JSONDecodeError as exc:
            error = FieldError(
                error_type=ErrorType.MALFORMED_JSON,
                field="root",
                message=f"Invalid JSON format: {exc.msg} at line {exc.lineno} col {exc.colno}",
                provided_value=raw_output,
            )
            return None, error

    def _validate_schema(
        self, data: dict[str, Any], raw_input: Any
    ) -> ValidationResult:
        """Validate parsed dictionary against the Pydantic schema and business rules."""
        try:
            validated_model = self.schema.model_validate(data)
        except ValidationError as exc:
            errors = self._map_pydantic_errors(exc)
            return ValidationResult(
                success=False,
                errors=errors,
                raw_input=raw_input,
                parsed_data=None,
            )

        rule_errors: list[FieldError] = []
        for rule in self.rules:
            rule_errors.extend(rule.check(validated_model))

        if rule_errors:
            return ValidationResult(
                success=False,
                errors=rule_errors,
                raw_input=raw_input,
                parsed_data=None,
            )

        return ValidationResult(
            success=True,
            errors=[],
            raw_input=raw_input,
            parsed_data=validated_model,
        )

    def _map_pydantic_errors(self, exc: ValidationError) -> list[FieldError]:
        """Convert Pydantic validation errors to SchemaSplint FieldErrors."""
        field_errors = []
        for err in exc.errors():
            loc_path = ".".join(str(loc) for loc in err.get("loc", [])) or "root"
            err_type = err.get("type", "")

            if "missing" in err_type:
                cat = ErrorType.MISSING_FIELD
            else:
                cat = ErrorType.TYPE_MISMATCH

            field_errors.append(
                FieldError(
                    error_type=cat,
                    field=loc_path,
                    message=err.get("msg", "Validation error"),
                    provided_value=err.get("input"),
                )
            )
        return field_errors
