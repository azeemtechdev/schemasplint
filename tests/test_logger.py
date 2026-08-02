"""
Unit tests for SQLite Logger module.
"""

from pydantic import BaseModel
from schemasplint import Guard, Logger


class SimpleModel(BaseModel):
    name: str
    score: int


def test_logger_manual_logging_and_summary(tmp_path):
    """Verify Logger writes records to SQLite and computes correct summary stats."""
    db_file = str(tmp_path / "test_schemasplint.db")
    logger = Logger(db_path=db_file)

    # Log 3 attempts: 2 passed, 1 failed, 1 repaired
    logger.log_attempt(
        schema_name="SimpleModel",
        success=True,
        error_types=[],
        repaired=False,
        duration_ms=1.2,
    )
    logger.log_attempt(
        schema_name="SimpleModel",
        success=True,
        error_types=[],
        repaired=True,
        duration_ms=2.5,
    )
    logger.log_attempt(
        schema_name="SimpleModel",
        success=False,
        error_types=["MissingField"],
        repaired=False,
        duration_ms=0.8,
    )

    summary = logger.get_summary()

    assert summary["total_runs"] == 3
    assert summary["passed"] == 2
    assert summary["failed"] == 1
    assert summary["pass_rate"] == 66.67
    assert summary["repaired_count"] == 1
    assert summary["avg_duration_ms"] > 0


def test_guard_logger_integration(tmp_path):
    """Verify Guard automatically writes to Logger when logger parameter is provided."""
    db_file = str(tmp_path / "guard_test.db")
    logger = Logger(db_path=db_file)
    guard = Guard(schema=SimpleModel, logger=logger)

    # Attempt 1: valid
    guard.validate({"name": "Alice", "score": 90})

    # Attempt 2: auto-repaired
    guard.validate('{"name": "Bob", "score": "80",}', auto_repair=True)

    # Attempt 3: invalid
    guard.validate({"score": 50})

    summary = logger.get_summary()
    assert summary["total_runs"] == 3
    assert summary["passed"] == 2
    assert summary["failed"] == 1
    assert summary["repaired_count"] == 1
