"""
Deterministic repair module to clean common LLM formatting mistakes in JSON.
"""

import json
import re
from typing import Any, Optional, Union
from pydantic import BaseModel
from pydantic.fields import FieldInfo


class RepairResult(BaseModel):
    """Result from attempting deterministic repair on JSON input."""

    repaired_output: Union[str, dict[str, Any]]
    repaired: bool
    changes: list[str]


def repair(
    raw_input: Union[str, dict[str, Any]],
    schema: Optional[type[BaseModel]] = None,
) -> RepairResult:
    """Attempt deterministic fixes for common LLM JSON errors without AI calls.

    Args:
        raw_input: The raw JSON string or dict to repair.
        schema: Optional Pydantic model class used for type coercion checks.

    Returns:
        RepairResult with repaired_output, repaired boolean, and log of changes.
    """
    changes: list[str] = []

    if isinstance(raw_input, dict):
        if schema:
            repaired_dict, coerced_changes = _coerce_numbers_dict(raw_input, schema)
            changes.extend(coerced_changes)
            return RepairResult(
                repaired_output=repaired_dict,
                repaired=len(changes) > 0,
                changes=changes,
            )
        return RepairResult(
            repaired_output=raw_input,
            repaired=False,
            changes=[],
        )

    text = str(raw_input)

    # Step 1: Strip markdown code fences
    text, stripped_fences = _strip_code_fences(text)
    if stripped_fences:
        changes.append("Removed markdown code fences")

    # Step 2: Trim non-JSON surrounding text
    text, trimmed_text = _extract_json_substring(text)
    if trimmed_text:
        changes.append("Trimmed surrounding non-JSON conversational text")

    # Step 3: Remove trailing commas
    text, removed_commas = _remove_trailing_commas(text)
    if removed_commas:
        changes.append("Removed trailing commas")

    # Step 4: Schema-guided numeric string coercion if schema provided
    if schema:
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                parsed, coerced_changes = _coerce_numbers_dict(parsed, schema)
                if coerced_changes:
                    changes.extend(coerced_changes)
                    text = json.dumps(parsed)
        except json.JSONDecodeError:
            pass  # Leave text as is if parsing fails

    return RepairResult(
        repaired_output=text,
        repaired=len(changes) > 0,
        changes=changes,
    )


def _strip_code_fences(text: str) -> tuple[str, bool]:
    """Strip ```json ... ``` markdown block wrappers."""
    pattern = r"```(?:json)?\s*(.*?)\s*```"
    match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip(), True
    return text.strip(), False


def _extract_json_substring(text: str) -> tuple[str, bool]:
    """Extract substring starting with first '{' or '[' and ending with last '}' or ']'."""
    first_brace = min(
        [i for i in (text.find("{"), text.find("[")) if i != -1], default=-1
    )
    last_brace = max(text.rfind("}"), text.rfind("]"))

    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        extracted = text[first_brace : last_brace + 1].strip()
        if extracted != text:
            return extracted, True
    return text, False


def _remove_trailing_commas(text: str) -> tuple[str, bool]:
    """Remove trailing commas before closing braces or brackets."""
    cleaned = re.sub(r",\s*([\}\]])", r"\1", text)
    return cleaned, cleaned != text


def _coerce_numbers_dict(
    data: dict[str, Any], schema: type[BaseModel]
) -> tuple[dict[str, Any], list[str]]:
    """Coerce string numbers to float/int if target schema expects numeric types."""
    changes: list[str] = []
    repaired_data = dict(data)
    fields = schema.model_fields

    for field_name, field_info in fields.items():
        if field_name not in repaired_data:
            continue

        val = repaired_data[field_name]
        expected_type = field_info.annotation

        if isinstance(val, str) and _is_numeric_type(expected_type):
            try:
                coerced = float(val) if "." in val else int(val)
                repaired_data[field_name] = coerced
                changes.append(f"Coerced field '{field_name}' from '{val}' to {coerced}")
            except ValueError:
                pass
        elif isinstance(val, list):
            item_type = _get_list_item_model(field_info)
            if item_type:
                new_list = []
                for idx, item in enumerate(val):
                    if isinstance(item, dict):
                        coerced_item, item_changes = _coerce_numbers_dict(item, item_type)
                        new_list.append(coerced_item)
                        for ch in item_changes:
                            changes.append(f"{field_name}[{idx}].{ch}")
                    else:
                        new_list.append(item)
                repaired_data[field_name] = new_list

    return repaired_data, changes


def _is_numeric_type(tp: Any) -> bool:
    """Check if field type annotation is numeric (int, float, or Optional[int/float])."""
    tp_str = str(tp)
    return "int" in tp_str or "float" in tp_str


def _get_list_item_model(field_info: FieldInfo) -> Optional[type[BaseModel]]:
    """Extract child Pydantic model from list field annotation if present."""
    annotation = field_info.annotation
    args = getattr(annotation, "__args__", None)
    if args:
        for arg in args:
            if isinstance(arg, type) and issubclass(arg, BaseModel):
                return arg
    return None
