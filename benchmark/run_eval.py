"""
Runs SchemaSplint against benchmark/corpus.json and reports:
  - overall pass rate with repair OFF vs repair ON
  - pass rate broken down by failure category
  - a bar chart image saved to benchmark/results_chart.png
  - a results table saved to benchmark/results.md (paste into README)

Usage:
    python benchmark/generate_corpus.py   # only needed once, or to regenerate
    python benchmark/run_eval.py
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from pydantic import BaseModel, Field
from schemasplint import Guard, OverlapRule, RangeRule


class Task(BaseModel):
    label: str
    start_time: str
    end_time: str
    priority: int = Field(default=1)


class DailySchedule(BaseModel):
    title: str
    tasks: list[Task]


def load_corpus() -> list[dict]:
    corpus_path = Path(__file__).parent / "corpus.json"
    if not corpus_path.exists():
        raise FileNotFoundError(
            "corpus.json not found. Run benchmark/generate_corpus.py first."
        )
    return json.loads(corpus_path.read_text())


def run_eval():
    corpus = load_corpus()

    guard = Guard(
        schema=DailySchedule,
        rules=[
            OverlapRule(items_field="tasks"),
            RangeRule(field="priority", min_value=1, max_value=5),
        ],
    )
    # RangeRule above checks a top-level field; our priority field lives on
    # each task, so we also need a small per-task range check.
    from schemasplint.rules import GuardrailRule
    from schemasplint.models import ErrorType, FieldError

    class TaskPriorityRangeRule(GuardrailRule):
        def check(self, data):
            violations = []
            dict_data = data.model_dump() if hasattr(data, "model_dump") else data
            for idx, task in enumerate(dict_data.get("tasks", [])):
                p = task.get("priority")
                if isinstance(p, (int, float)) and not (1 <= p <= 5):
                    violations.append(FieldError(
                        error_type=ErrorType.BUSINESS_RULE_VIOLATION,
                        field=f"tasks[{idx}].priority",
                        message=f"Priority {p} is outside allowed range 1-5",
                        provided_value=p,
                    ))
            return violations

    guard.rules = [OverlapRule(items_field="tasks"), TaskPriorityRangeRule()]

    results_raw = []
    results_repaired = []
    category_stats = defaultdict(lambda: {"raw_pass": 0, "repaired_pass": 0, "total": 0})

    for example in corpus:
        category = example["category"]
        raw_output = example["raw_output"]

        raw_result = guard.validate(raw_output, auto_repair=False)
        repaired_result = guard.validate(raw_output, auto_repair=True)

        results_raw.append(raw_result.success)
        results_repaired.append(repaired_result.success)

        category_stats[category]["total"] += 1
        if raw_result.success:
            category_stats[category]["raw_pass"] += 1
        if repaired_result.success:
            category_stats[category]["repaired_pass"] += 1

    total = len(corpus)
    raw_pass_rate = 100 * sum(results_raw) / total
    repaired_pass_rate = 100 * sum(results_repaired) / total

    print("=" * 70)
    print(" SCHEMASPLINT BENCHMARK RESULTS ")
    print("=" * 70)
    print(f"Total examples tested   : {total}")
    print(f"Pass rate WITHOUT repair: {raw_pass_rate:.1f}%")
    print(f"Pass rate WITH repair   : {repaired_pass_rate:.1f}%")
    print(f"Improvement             : +{repaired_pass_rate - raw_pass_rate:.1f} points")
    print("-" * 70)
    print(f"{'Category':<25}{'Raw Pass %':<15}{'Repaired Pass %':<18}")
    print("-" * 70)

    md_lines = [
        "## Benchmark Results\n",
        f"Tested against {total} programmatically generated examples across "
        f"{len(category_stats)} known LLM-output failure categories "
        f"(markdown fences, trailing commas, conversational wrapper text, "
        f"numeric-string type mismatches, missing fields, broken syntax, "
        f"and business-rule violations).\n",
        f"- **Pass rate without repair:** {raw_pass_rate:.1f}%",
        f"- **Pass rate with SchemaSplint auto-repair:** {repaired_pass_rate:.1f}%",
        f"- **Improvement:** +{repaired_pass_rate - raw_pass_rate:.1f} percentage points\n",
        "| Category | Raw Pass % | Repaired Pass % |",
        "|---|---|---|",
    ]

    categories = []
    raw_rates = []
    repaired_rates = []

    for category, stats in sorted(category_stats.items()):
        raw_pct = 100 * stats["raw_pass"] / stats["total"]
        repaired_pct = 100 * stats["repaired_pass"] / stats["total"]
        print(f"{category:<25}{raw_pct:<15.1f}{repaired_pct:<18.1f}")
        md_lines.append(f"| {category} | {raw_pct:.1f}% | {repaired_pct:.1f}% |")
        categories.append(category)
        raw_rates.append(raw_pct)
        repaired_rates.append(repaired_pct)

    print("=" * 70)

    md_lines.append(
        "\n*Note: categories like `missing_field`, `broken_syntax`, "
        "`overlap_violation`, and `range_violation` correctly stay at 0% "
        "even after repair — these represent cases where data is truly "
        "missing or a real business rule is broken, which a deterministic "
        "repair layer should never silently paper over.*\n"
    )

    results_md_path = Path(__file__).parent / "results.md"
    results_md_path.write_text("\n".join(md_lines))
    print(f"\nMarkdown results saved to {results_md_path}")

    make_chart(categories, raw_rates, repaired_rates)


def make_chart(categories, raw_rates, repaired_rates):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    x = np.arange(len(categories))
    width = 0.35

    fig, ax = plt.subplots(figsize=(11, 6))
    ax.bar(x - width / 2, raw_rates, width, label="Without repair", color="#d9534f")
    ax.bar(x + width / 2, repaired_rates, width, label="With SchemaSplint repair", color="#5cb85c")

    ax.set_ylabel("Pass rate (%)")
    ax.set_title("SchemaSplint: Pass Rate by Failure Category")
    ax.set_xticks(x)
    ax.set_xticklabels(categories, rotation=30, ha="right")
    ax.set_ylim(0, 105)
    ax.legend()
    fig.tight_layout()

    out_path = Path(__file__).parent / "results_chart.png"
    fig.savefig(out_path, dpi=150)
    print(f"Chart saved to {out_path}")


if __name__ == "__main__":
    run_eval()
