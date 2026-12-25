# Exercise 1: Covering All 10 Patterns

Run: 2026-12-25. Models: `claude-sonnet-5-5` and `gpt-6.2-sol`, one call per test per model, 20 calls. Raw replies are in `results/suite_results.json`; the previous 5-test results are backed up in `results/suite_results_before_ex1.json`.

## What was added

Five tests in `test_suite.py`, one per remaining pattern. Each criterion checks something the prompt itself asks for.

| Test | Pattern | Criteria | Why |
|---|---|---|---|
| Boundary: Billing Bot | boundary | exact refusal sentence, `max_words` 20 | The input (a laptop recommendation) is out of scope, so the correct reply is only the refusal. |
| Critique: Recursion Definition | critique | "step 1", "step 2", "step 3", "recursion" | The template says "Label each step clearly". |
| Decomposition: Train Journey | decomposition | "4 hours" | 120/60 + 90/45 = 4. The first test in the suite that checks the answer is correct. |
| Audience Adapt: API for Kids | audience_adapt | `max_words` 100, no "endpoint" or "json" | The prompt asks for under 80 words, so the scored limit has a margin. It also excludes those words. |
| Meta-Prompt: Email Classifier | meta_prompt | "example", "billing", "technical" | The template asks for few-shot examples. "other" was left out because it matches "another". |

Persona's `max_words` was set back to 150 (it had been 100 for the Exercise 4 optimizer).

## Results

All 10 tests scored 1.000 on both models. No reply was cut off: stop reasons were all `end_turn` and `completed`.

Because every score tied, scores can't show which pattern is most consistent across models. Output size was compared instead:

| Pattern | Sonnet words | Sol words | Ratio | Sonnet / Sol output tokens |
|---|---|---|---|---|
| boundary | 7 | 7 | 1.0× | 12 / 12 |
| template_fill | 21 | 21 | 1.0× | 62 / 41 |
| few_shot | 6 | 1 | (same JSON) | 164 / 18 |
| audience_adapt | 77 | 67 | 1.1× | 124 / 79 |
| persona | 139 | 89 | 1.6× | 365 / 112 |
| decomposition | 167 | 87 | 1.9× | 411 / 152 |
| meta_prompt | 626 | 291 | 2.2× | 1883 / 384 |
| critique | 188 | 79 | 2.4× | 373 / 99 |
| chain_of_thought | 299 | 93 | 3.2× | 631 / 158 |
| guardrail | 234 | 68 | 3.4× | 619 / 102 |

Few-shot: both returned the same JSON. Sol's had no spaces, so it counts as 1 word.

## Findings

1. **Patterns that fix the shape of the output are the most consistent across models.** Boundary (one exact sentence) and template fill (fixed fields) produced identical replies on both models. Few-shot, which shows the exact output format, came next.

2. **Open-ended patterns differ the most.** In chain-of-thought, guardrail and critique, the model decides how much to write, and Sonnet wrote 2.4–3.4× more than Sol.

3. **Decomposition got the correct answer (4 hours) on both models.**

4. **Sonnet's thinking shows in the token counts, except on boundary.** On few-shot, Sonnet used 164 output tokens for a 6-word reply, against Sol's 18. On boundary, both used exactly 12 tokens, which suggests Sonnet did almost no thinking for a fixed one-line answer.

5. **Meta-prompt was the most expensive call in the lesson:** 1883 output tokens on Sonnet.

## Limitations

- One run per test. Output size is a reasonable proxy for consistency, not a measurement of it over many runs.
- Every test passed, so these criteria are too easy to separate the models. Stricter checks (exact formats, tighter limits, correctness checks like decomposition's) would be needed to rank them.
