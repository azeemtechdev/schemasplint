"""
Generates a benchmark corpus of "messy" LLM-style JSON outputs.

This does NOT call any AI model — it builds realistic messy outputs by
programmatically mutating clean, valid schedule data in the same ways
real LLMs commonly mess up JSON (markdown fences, trailing commas,
conversational wrapper text, numeric strings instead of numbers, missing
fields, broken syntax, and business-rule violations like overlapping
time slots).

Run this once to produce benchmark/corpus.json, then run run_eval.py
to score SchemaSplint against it.

If you want an even more realistic corpus later, you can swap this out
for real Gemini-generated messy outputs using generate_corpus_gemini.py
(requires your own free Gemini API key, run locally).
"""

import json
import random
from pathlib import Path

random.seed(42)

TASK_NAMES = [
    "Morning Workout", "Team Standup", "Code Review", "Client Demo",
    "Deep Work Block", "Lunch Break", "1-on-1 Meeting", "Project Sync",
    "Design Review", "Sprint Planning", "Email Triage", "Draft Proposal",
    "Customer Call", "Retrospective", "Onboarding Session", "Budget Review",
]

TITLES = [
    "Morning Routine", "Afternoon Work", "Product Launch Day",
    "Engineering Sprint", "Client Onboarding", "Weekly Planning",
]


def make_clean_record(idx: int) -> dict:
    """Build one clean, valid DailySchedule-shaped record."""
    num_tasks = random.choice([1, 2, 3])
    start_hour = random.randint(7, 15)
    tasks = []
    hour = start_hour
    for i in range(num_tasks):
        end_hour = hour + 1
        tasks.append({
            "label": random.choice(TASK_NAMES),
            "start_time": f"{hour:02d}:00",
            "end_time": f"{end_hour:02d}:00",
            "priority": random.randint(1, 5),
        })
        hour = end_hour + 1  # gap, no overlap
    return {
        "title": f"{random.choice(TITLES)} #{idx}",
        "tasks": tasks,
    }


def to_json_str(record: dict) -> str:
    return json.dumps(record, indent=4)


# --- Mutation functions: each returns (mutated_string, expected_pass_raw, expected_pass_after_repair) ---

def mutate_clean(record: dict):
    s = to_json_str(record)
    return s, True, True


def mutate_markdown_fence(record: dict):
    s = to_json_str(record)
    wrapped = f"```json\n{s}\n```"
    return wrapped, False, True


def mutate_conversational_wrapper(record: dict):
    s = to_json_str(record)
    wrapped = f"Sure! Here is the schedule you asked for:\n\n{s}\n\nLet me know if you'd like changes!"
    return wrapped, False, True


def mutate_trailing_comma(record: dict):
    s = to_json_str(record)
    # inject a trailing comma before the final closing brace of the tasks list
    s = s.replace("        }\n    ]", "        },\n    ]", 1)
    return s, False, True


def mutate_numeric_string(record: dict):
    mutated = json.loads(json.dumps(record))
    for t in mutated["tasks"]:
        t["priority"] = str(t["priority"])
    s = to_json_str(mutated)
    return s, False, True


def mutate_combined_messy(record: dict):
    mutated = json.loads(json.dumps(record))
    for t in mutated["tasks"]:
        t["priority"] = str(t["priority"])
    s = to_json_str(mutated)
    s = s.replace("        }\n    ]", "        },\n    ]", 1)
    wrapped = f"Here's your schedule:\n```json\n{s}\n```\nHope that helps!"
    return wrapped, False, True


def mutate_missing_field(record: dict):
    mutated = json.loads(json.dumps(record))
    if mutated["tasks"]:
        del mutated["tasks"][0]["label"]
    s = to_json_str(mutated)
    return s, False, False  # repair cannot invent missing required data


def mutate_broken_syntax(record: dict):
    s = to_json_str(record)
    # remove a closing brace to make it truly unparseable
    s = s.rstrip()
    if s.endswith("}"):
        s = s[:-1]
    return s, False, False


def mutate_overlap_violation(record: dict):
    mutated = json.loads(json.dumps(record))
    if len(mutated["tasks"]) < 2:
        # force at least two overlapping tasks
        mutated["tasks"] = [
            {"label": "Project Sync", "start_time": "10:00", "end_time": "11:30", "priority": 1},
            {"label": "1-on-1 Meeting", "start_time": "11:00", "end_time": "12:00", "priority": 2},
        ]
    else:
        mutated["tasks"][1]["start_time"] = mutated["tasks"][0]["start_time"]
        mutated["tasks"][1]["end_time"] = mutated["tasks"][0]["end_time"]
    s = to_json_str(mutated)
    # valid syntax and schema, but violates business rule -> repair can't/shouldn't fix this
    return s, False, False


def mutate_range_violation(record: dict):
    mutated = json.loads(json.dumps(record))
    if mutated["tasks"]:
        mutated["tasks"][0]["priority"] = 99  # out of allowed 1-5 range
    s = to_json_str(mutated)
    return s, False, False


MUTATIONS = [
    ("clean_valid", mutate_clean),
    ("markdown_fence", mutate_markdown_fence),
    ("conversational_wrapper", mutate_conversational_wrapper),
    ("trailing_comma", mutate_trailing_comma),
    ("numeric_string", mutate_numeric_string),
    ("combined_messy", mutate_combined_messy),
    ("missing_field", mutate_missing_field),
    ("broken_syntax", mutate_broken_syntax),
    ("overlap_violation", mutate_overlap_violation),
    ("range_violation", mutate_range_violation),
]


def build_corpus(records_per_category: int = 12) -> list[dict]:
    corpus = []
    example_id = 1
    for category, mutate_fn in MUTATIONS:
        for i in range(records_per_category):
            base_record = make_clean_record(example_id)
            raw_output, expect_raw, expect_repaired = mutate_fn(base_record)
            corpus.append({
                "id": example_id,
                "category": category,
                "raw_output": raw_output,
                "expected_pass_raw": expect_raw,
                "expected_pass_after_repair": expect_repaired,
            })
            example_id += 1
    return corpus


if __name__ == "__main__":
    corpus = build_corpus(records_per_category=12)
    out_path = Path(__file__).parent / "corpus.json"
    out_path.write_text(json.dumps(corpus, indent=2))
    print(f"Generated {len(corpus)} examples across {len(MUTATIONS)} categories.")
    print(f"Saved to {out_path}")
