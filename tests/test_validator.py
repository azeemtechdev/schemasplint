"""
Unit tests for the Guard core validator.
"""

from pydantic import BaseModel
from schemasplint import ErrorType, Guard


class UserProfile(BaseModel):
    name: str
    age: int
    is_active: bool = True


def test_valid_dict_input():
    """Verify valid dictionary input passes validation."""
    guard = Guard(schema=UserProfile)
    raw_data = {"name": "Alice", "age": 30, "is_active": True}

    result = guard.validate(raw_data)

    assert result.success is True
    assert len(result.errors) == 0
    assert result.parsed_data.name == "Alice"
    assert result.parsed_data.age == 30


def test_valid_json_string_input():
    """Verify valid JSON string passes validation."""
    guard = Guard(schema=UserProfile)
    raw_json = '{"name": "Bob", "age": 25}'

    result = guard.validate(raw_json)

    assert result.success is True
    assert len(result.errors) == 0
    assert result.parsed_data.name == "Bob"
    assert result.parsed_data.age == 25
    assert result.parsed_data.is_active is True


def test_missing_field_error():
    """Verify missing required field produces MissingField error."""
    guard = Guard(schema=UserProfile)
    raw_data = {"age": 40}  # missing 'name'

    result = guard.validate(raw_data)

    assert result.success is False
    assert result.parsed_data is None
    assert len(result.errors) == 1
    assert result.errors[0].error_type == ErrorType.MISSING_FIELD
    assert result.errors[0].field == "name"


def test_type_mismatch_error():
    """Verify incorrect field type produces TypeMismatch error."""
    guard = Guard(schema=UserProfile)
    raw_data = {"name": "Charlie", "age": "not-a-number"}

    result = guard.validate(raw_data)

    assert result.success is False
    assert result.parsed_data is None
    assert len(result.errors) >= 1
    error = result.errors[0]
    assert error.error_type == ErrorType.TYPE_MISMATCH
    assert error.field == "age"


def test_malformed_json_error():
    """Verify invalid JSON string produces MalformedJSON error."""
    guard = Guard(schema=UserProfile)
    broken_json = '{"name": "David", "age": 30'  # missing closing brace

    result = guard.validate(broken_json)

    assert result.success is False
    assert result.parsed_data is None
    assert len(result.errors) == 1
    assert result.errors[0].error_type == ErrorType.MALFORMED_JSON
    assert result.errors[0].field == "root"
