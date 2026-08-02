"""
Unit tests for the deterministic repair layer.
"""

from pydantic import BaseModel
from schemasplint import Guard, repair


class ProductSchema(BaseModel):
    title: str
    price: float
    quantity: int


def test_strip_markdown_code_fences():
    """Verify markdown code fences are cleanly removed."""
    raw = "```json\n{\"title\": \"Widget\", \"price\": 19.99, \"quantity\": 5}\n```"
    res = repair(raw)
    assert res.repaired is True
    assert "Removed markdown code fences" in res.changes
    assert res.repaired_output == '{"title": "Widget", "price": 19.99, "quantity": 5}'


def test_remove_trailing_commas():
    """Verify trailing commas inside JSON objects/arrays are removed."""
    raw = '{"title": "Gadget", "price": 29.99, "quantity": 10,}'
    res = repair(raw)
    assert res.repaired is True
    assert "Removed trailing commas" in res.changes
    assert res.repaired_output == '{"title": "Gadget", "price": 29.99, "quantity": 10}'


test_conversational_text = """
Here is the JSON you requested:
{
    "title": "Book",
    "price": 15.00,
    "quantity": 2
}
Hope this helps!
"""


def test_trim_surrounding_text():
    """Verify surrounding conversational text is trimmed off."""
    res = repair(test_conversational_text)
    assert res.repaired is True
    assert "Trimmed surrounding non-JSON conversational text" in res.changes
    assert res.repaired_output.startswith("{")
    assert res.repaired_output.endswith("}")


def test_coerce_numeric_strings():
    """Verify numeric strings are coerced to numbers when expected by schema."""
    raw = '{"title": "Tool", "price": "49.99", "quantity": "3"}'
    res = repair(raw, schema=ProductSchema)
    assert res.repaired is True
    assert any("Coerced field" in c for c in res.changes)


def test_guard_auto_repair_integration():
    """Verify Guard seamlessly repairs and validates broken LLM JSON."""
    broken_llm_output = """
    Sure, here is the generated product:
    ```json
    {
        "title": "Camera",
        "price": "299.99",
        "quantity": "1",
    }
    ```
    """
    guard = Guard(schema=ProductSchema)
    result = guard.validate(broken_llm_output, auto_repair=True)

    assert result.success is True
    assert result.repaired is True
    assert len(result.repair_changes) >= 2
    assert result.parsed_data.title == "Camera"
    assert result.parsed_data.price == 299.99
    assert result.parsed_data.quantity == 1
