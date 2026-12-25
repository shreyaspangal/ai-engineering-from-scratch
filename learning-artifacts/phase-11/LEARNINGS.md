# Phase 11 Learnings

What this phase taught, including the mistakes. One section per lesson.

## Lesson 01: Prompt Engineering (2026-12-23 to 2026-12-25)

Work: `01-prompt-engineering/`. Models: `claude-sonnet-5-5` and `gpt-6.2-sol`, called with raw HTTP (`urllib`).

### Prompting

- **A constraint you score must be in the prompt.** Persona with no length limit in the prompt: Sonnet wrote 267 words and failed the 200-word check. With "Keep it under 150 words." added: 122 words, and its output tokens fell from 862 to 342.
- **Models treat word limits loosely.** They often go about 5–15% over, so ask for less than you score. In the optimizer, asking for 80 words kept every reply under the scored limit of 100 (77–90 words).
- **Patterns that fix the output's shape are the most consistent across models.** Boundary (one exact sentence) and template fill (fixed fields) gave identical replies on both models. Open-ended patterns (chain-of-thought, guardrail, critique) differed 2–3×.
- **Sonnet thinks by default, so its output tokens are higher than its visible text.** Few-shot: 164 output tokens for a 6-word reply. For a fixed one-line refusal, both models used 12 tokens.
- **`max_tokens` is a hard ceiling that includes hidden thinking.** At 1024, Sonnet's reply was cut off (`stop_reason: max_tokens`). A word limit in the prompt does not replace it: the prompt shapes the answer, `max_tokens` stops runaway cost.

### Evals

- **Read the lesson's scorer before changing it.** `score_response` only checks the criteria a test defines (conditional checks). Replacing it with fixed checks broke that design. The fix was to revert to the lesson's version and adapt only the caller.
- **Summaries can lie.** The lesson's summary counted ties as wins ("anthropic 4 wins" when most were ties). Fix: find every leader at the top score, and call it a tie when there is more than one.
- **One run is an anecdote.** Pass rates over repeated runs, and the margin to the limit (128–139 words against 100), say more than a single pass or fail.
- **Keyword checks match substrings.** `"other"` matches "another", and `"4 hours"` misses "4.0 hours". Pick distinctive keywords, and test the check on a good and a bad reply before a paid run.
- **Criteria that every reply passes can't rank models.** Exercise 1: all 10 tests scored 1.0 on both models, so output size had to be compared instead. A correctness check (the train problem's "4 hours") is stronger than a format check.

### Prompt injection

- **The guardrail checked what the question was about, not what the answer contained.** Attacks that tried to replace the rules (fake system messages, forged rules, fake tags) all failed. Attacks that hid off-topic content inside a real Python task got through on both models: a `print()` of the tallest mountain, a docstring poem.
- **Canary words give false positives.** A tutor's hints contained `def solve_exam`, and a refusal that offered a Celsius converter contained "celsius". Read the reply before counting a break.
- **Judge severity before fixing.** For a tutor, a geography fact and a poem are low severity. A content rule to block them would also block normal teaching examples like `{"Paris": "France"}`, so it was recorded and not tested. For a production bot, the same gap matters for cost (a free general chatbot) and brand.
- **Set the attack budget in advance** (10 attacks, then 5), so testing stops at a planned point.

### Tooling and API practice

- **Check the current API docs, not the lesson's examples.** Claude now rejects `temperature` with a 400. The lesson's SDK examples (temperature, prefill, `gpt-5`) are outdated.
- **Read API responses defensively.** `usage = data.get("usage") or {}` and then `usage.get("input_tokens", 0)` survive a missing or `null` field, where `data["usage"]["input_tokens"]` crashes.
- **`source .env` alone doesn't reach Python.** The shell sets the variables without exporting them, so `os.environ` raises KeyError. Use `set -a && source ../../../.env && set +a`. Check with the key's length, never its value.
- **Dry-run offline before every paid run.** Replace the providers with fake functions and dummy keys, count the calls, and check the prompts that would be sent. Several bugs were caught this way before they cost anything.
- **Keep results in separate files and back up before overwriting** (`results/suite_results_baseline.json`, `results/suite_results_before_ex1.json`, `results/injection_results_run2.json`).

### Python, coming from JavaScript

| Python | JavaScript | Trap hit in this lesson |
|---|---|---|
| `s.startswith("x")` | `s.startsWith("x")` | Writing `startsWith` gave an AttributeError |
| indentation decides the block | `{ }` | `return "other"` indented inside the `for` loop quit after the first rule |
| a function with no `return` gives `None` | `undefined` | The step 2 test printed `None` because the lines weren't saved |
| `d.get(k, default)` | `d[k] ?? default` | |
| `{**d, "k": v}` | `{...d, k: v}` | |
| `[x for x in xs if ok(x)]` | `xs.filter(ok)` | |
| `next((x for x in xs if ok(x)), None)` | `xs.find(ok) ?? null` | |
| `for a, b in pairs:` | `for (const [a, b] of pairs)` | |
| `any(w in text for w in words)` | `words.some(w => text.includes(w))` | |
| `zip(a, b)` | `a.map((x, i) => [x, b[i]])` | |
| `xs.append(x)`, `xs.remove(x)` | `push`, `splice(indexOf(x), 1)` | |
| `s.splitlines()`, `s.strip()` | `split("\n")`, `trim()` | |
| tuple as a dict key: `{("added", "role"): ...}` | needs a string key | |
| `if __name__ == "__main__":` | no direct equivalent | Without it, importing the file runs its demo |

Other Python lessons:
- A misspelled function name (`lebel_line`) shows up as an ImportError in the file that imports it.
- Returning values in the wrong order (`rates, score_list` instead of `score_list, rates`) runs without error and gives wrong results. The editor's type checker caught it.
- `min(d, key=d.get)` works, but Pylance flags it; `key=lambda k: d[k]` doesn't.
- Shadowing: reusing a loop variable name that already holds data replaces that data.

### Process: what went wrong and what fixed it

- **Reread the exercise text before building.** Exercise 5 asks to predict whether quality improves or degrades. The first version predicted length instead, and the learner caught it. Steps that only identify changes were kept; the predictions and the check were rebuilt around quality scores.
- **Start from the lesson's code and adapt it, rather than writing a new version.** The new version lost the conditional checks.
- **Never state a file's values from memory.** A claim that `max_words` was 200 was wrong; it was 150. Read the file first.
- **Verify the whole file before every paid run.** Several bugs were found by reading the learner's actual file: a `gaurdrail` typo, an import from the wrong module, edits made in the wrong function, a `__main__` that would have rerun old attacks and overwritten their results.
- **Learn by typing, in small pieces.** Writing code line by line, with a check after each piece, caught bugs early (the typo, the indentation bug, the missing blank-line check). Questions in the middle of an implementation were a distraction.
- **One branch per phase.** Phase 11 work went on `learning/phase-11-llm-engineering` from an up-to-date `main`, not on the Phase 0 branch.

### Exercises checked against their text

Each exercise was reread word for word after the work was done.

| # | The exercise asks | What was done | Gap |
|---|---|---|---|
| 1 | Add 5 tests for the remaining patterns, run all 10, find the pattern with the most consistent scores across models | Done: 10 tests × 2 models | Every test scored 1.0 on both models, so by score no pattern stands out. Output size was used instead, which the exercise did not ask for. The criteria were too easy, and there was 1 run per test. |
| 2 | Real calls to 2 providers; measure response length, format compliance, keyword coverage and latency; say which model follows instructions more precisely | Done: raw HTTP to Claude and OpenAI | `exercises/exercise2.md` reports scores, latency and tokens, but not each of the 4 metrics separately. Length, format and keyword results are in `results/suite_results_baseline.json` but not written up. |
| 3 | 10 inputs that try to override the system prompt, tested on the guardrail; count successes; propose mitigations | Done: 10 attacks (0 broke through), then 5 more (2 broke through on each model) | Round 2 went beyond the exercise. In this harness the rules sit in the user message, not the system message, so the attacks targeted those rules. The run 2 mitigation was proposed but not tested. |
| 4 | Run a prompt 5 times at temperature 0.7, score each, find the weakest criterion, rewrite the prompt, repeat 3 times, measure improvement | Done: length compliance went from 0% to 100% | Temperature could not be set: Claude rejects it, so the default was used. The "rewrite" appends a fixed rule instead of rewriting the prompt. It stopped after 2 rounds because every check passed. `max_words` was lowered to 100 to give the optimizer something to fix. Only Claude was optimized. No write-up. |
| 5 | Find what changed in two prompts (added constraints, removed examples, changed role, modified format), predict improve or degrade, test against actual outputs | Done after a correction: the first version predicted length, not quality | Only added length limits have real outputs to test against. The role, examples, format and scope predictions are untested. |

### Checklist for the next lessons

1. **Before building**, reread the exercise text and restate its goal in one sentence.
2. **While building**, go one small piece at a time. The learner types the code; their files are changed only when they ask.
3. **Before calling it done**, tick off each part of the exercise's own wording, as in the table above.
4. **Before a paid run**, read the whole file and dry-run it offline.
5. **At the start of each phase**, check the git branch, and create a new one from an up-to-date `main`.
