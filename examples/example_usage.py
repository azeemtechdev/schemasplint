"""
SchemaSplint Example Usage Script.

Demonstrates validating and auto-repairing LLM JSON responses against
a daily schedule Pydantic schema with business rule guardrails.
"""

import os
import sys

# Ensure 'src' directory is in Python path for standalone script execution
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../src")))

from pydantic import BaseModel, Field
from schemasplint import Guard, Logger, OverlapRule


# 1. Define Pydantic Schema
class Task(BaseModel):
    label: str
    start_time: str
    end_time: str
    priority: int = Field(default=1)


class DailySchedule(BaseModel):
    title: str
    tasks: list[Task]


# 2. Hardcoded Example LLM Outputs (2 valid/repaired, 3 broken)
EXAMPLES = [
    {
        "name": "Example 1: Perfectly Valid JSON",
        "raw_json": """
        {
            "title": "Morning Routine",
            "tasks": [
                {"label": "Morning Workout", "start_time": "07:00", "end_time": "08:00", "priority": 1},
                {"label": "Team Standup", "start_time": "09:00", "end_time": "09:30", "priority": 2}
            ]
        }
        """,
    },
    {
        "name": "Example 2: Messy LLM Formatting (Repaired)",
        "raw_json": """
        Here is the schedule you requested:
        ```json
        {
            "title": "Afternoon Work",
            "tasks": [
                {"label": "Code Review", "start_time": "13:00", "end_time": "14:00", "priority": "1"},
                {"label": "Client Demo", "start_time": "14:30", "end_time": "15:30", "priority": "3"},
            ]
        }
        ```
        Hope this helps!
        """,
    },
    {
        "name": "Example 3: Malformed JSON Syntax",
        "raw_json": """
        {
            "title": "Broken Output",
            "tasks": [
                {"label": "Draft Proposal", "start_time": "10:00", "end_time": "11:00"
        """,
    },
    {
        "name": "Example 4: Missing Required Field",
        "raw_json": """
        {
            "title": "Incomplete Schedule",
            "tasks": [
                {"start_time": "10:00", "end_time": "11:00", "priority": 1}
            ]
        }
        """,
    },
    {
        "name": "Example 5: Overlapping Schedule Slots (Business Rule Violation)",
        "raw_json": """
        {
            "title": "Conflicting Schedule",
            "tasks": [
                {"label": "Project Sync", "start_time": "10:00", "end_time": "11:30", "priority": 1},
                {"label": "1-on-1 Meeting", "start_time": "11:00", "end_time": "12:00", "priority": 2}
            ]
        }
        """,
    },
]


def main():
    # 3. Initialize Logger and Guard with OverlapRule
    logger = Logger("example_logs.db")
    guard = Guard(
        schema=DailySchedule,
        rules=[OverlapRule(items_field="tasks")],
        logger=logger,
    )

    print("=" * 70)
    print(" SCHEMASPLINT DEMONSTRATION ")
    print("=" * 70 + "\n")

    # 4. Process each example
    for idx, item in enumerate(EXAMPLES, start=1):
        print(f"[{idx}] {item['name']}")
        result = guard.validate(item["raw_json"], auto_repair=True)

        if result.success:
            print("  Status: PASSED")
            if result.repaired:
                print("  Auto-Repair Applied:")
                for change in result.repair_changes:
                    print(f"    - {change}")
            print(f"  Parsed Title: '{result.parsed_data.title}'")
            print(f"  Parsed Tasks: {len(result.parsed_data.tasks)} items")
        else:
            print("  Status: FAILED")
            if result.repaired:
                print("  Auto-Repair Attempted:")
                for change in result.repair_changes:
                    print(f"    - {change}")
            print("  Errors Detected:")
            for err in result.errors:
                print(f"    - [{err.error_type.value}] {err.field}: {err.message}")

        print("-" * 70 + "\n")

    # 5. Print SQLite Logger Summary
    summary = logger.get_summary()
    print("=" * 70)
    print(" SQLITE LOGGING SUMMARY ")
    print("=" * 70)
    print(f"Total Runs Analyzed : {summary['total_runs']}")
    print(f"Passed              : {summary['passed']}")
    print(f"Failed              : {summary['failed']}")
    print(f"Pass Rate           : {summary['pass_rate']}%")
    print(f"Repaired Runs       : {summary['repaired_count']}")
    print(f"Avg Validation Time : {summary['avg_duration_ms']} ms")
    print("=" * 70)


if __name__ == "__main__":
    main()
