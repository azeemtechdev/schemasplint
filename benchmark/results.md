## Benchmark Results

Tested against 120 programmatically generated examples across 10 known LLM-output failure categories (markdown fences, trailing commas, conversational wrapper text, numeric-string type mismatches, missing fields, broken syntax, and business-rule violations).

- **Pass rate without repair:** 20.0%
- **Pass rate with SchemaSplint auto-repair:** 60.0%
- **Improvement:** +40.0 percentage points

| Category | Raw Pass % | Repaired Pass % |
|---|---|---|
| broken_syntax | 0.0% | 0.0% |
| clean_valid | 100.0% | 100.0% |
| combined_messy | 0.0% | 100.0% |
| conversational_wrapper | 0.0% | 100.0% |
| markdown_fence | 0.0% | 100.0% |
| missing_field | 0.0% | 0.0% |
| numeric_string | 100.0% | 100.0% |
| overlap_violation | 0.0% | 0.0% |
| range_violation | 0.0% | 0.0% |
| trailing_comma | 0.0% | 100.0% |

*Note: categories like `missing_field`, `broken_syntax`, `overlap_violation`, and `range_violation` correctly stay at 0% even after repair — these represent cases where data is truly missing or a real business rule is broken, which a deterministic repair layer should never silently paper over.*
