# Architecture: Phase 11, Lesson 01, Prompt Engineering

How the pieces of this folder fit together: what each file and function does, what data moves between them, where results are saved, and how to run each piece. Lesson text: `phases/11-llm-engineering/01-prompt-engineering/docs/en.md`.

## Folder layout

| Path | Job | Calls the paid APIs? |
|---|---|---|
| `prompt_patterns.py` | `PROMPT_PATTERNS`: the 10 prompt templates (data only) | no |
| `builder.py` | `build_prompt`: fills a template with values | no |
| `test_suite.py` | `TEST_SUITE`: 10 tests, one per pattern, with scoring criteria (data only) | no |
| `injection_attacks.py` | `INJECTION_ATTACKS` (10) and `ROUND_2_ATTACKS` (5) (data only) | no |
| `providers.py` | sends prompts to Anthropic and OpenAI over HTTP | **yes** |
| `scoring.py` | scores a reply against criteria; pure functions | no |
| `harness.py` | the main file: runs the experiments, saves results, command-line menu | **yes**, through `providers.py` |
| `prompt_diff.py` | Exercise 5: labels prompt changes and predicts their effect | no, reads saved results |
| `tests/test_pieces.py` | 16 unit tests for the functions that make no API calls | no |
| `results/` | every JSON result file | n/a |
| `exercises/` | write-ups for exercises 1, 2, 3 and 5 (no write-up for 4) | n/a |

## How the files connect

An arrow means "imports from".

```mermaid
graph TD
    harness[harness.py<br/>runners + menu] --> builder[builder.py]
    harness --> providers[providers.py<br/>HTTP, costs money]
    harness --> scoring[scoring.py<br/>pure scoring]
    harness --> test_suite[test_suite.py<br/>TEST_SUITE]
    harness --> attacks[injection_attacks.py]
    harness --> patterns[prompt_patterns.py<br/>PROMPT_PATTERNS]
    builder --> patterns
    prompt_diff[prompt_diff.py] --> builder
    prompt_diff --> scoring
    prompt_diff -->|load_json| harness
    tests[tests/test_pieces.py] --> builder
    tests --> scoring
    tests --> prompt_diff
    tests -->|find_test| harness
    harness -->|save_json| results[("results/ JSON files")]
    prompt_diff -->|reads| results
```

## The flow of one test

What happens for each test when you run `python3 harness.py suite`:

```mermaid
sequenceDiagram
    participant H as harness.run_test_suite
    participant B as builder.build_prompt
    participant P as providers.run_prompt_test
    participant S as scoring.compare_models
    H->>B: pattern name + variables from TEST_SUITE
    B-->>H: prompt dict (system, user, ...)
    H->>P: prompt dict
    P->>P: call_anthropic and call_openai in parallel threads
    P-->>H: {provider: result dict}
    H->>S: results + test criteria
    S->>S: score_response on each reply
    S-->>H: comparison, ranked
    H->>H: print table, count wins and ties
    H->>H: save_json to results/suite_results.json
```

## Data shapes

These dicts are passed between functions. Knowing them makes every function signature readable.

**Pattern** (one value in `PROMPT_PATTERNS`, key = pattern name such as `"boundary"`):

```python
{
    "name": "Boundary Pattern",
    "template": "You are an assistant that ONLY handles {scope}. ...",  # {placeholders}
    "variables": ["scope", "refusal_message", "user_input"],          # every placeholder
    "temperature": 0.0,       # the lesson's recommendation; never sent (see "Differences")
    "description": "Hard boundary on what the model will and will not respond to",
}
```

**Prompt dict** (returned by `build_prompt`, accepted by every provider):

```python
{
    "system": "You are an AI assistant using the Boundary Pattern.",
    "user": "You are an assistant that ONLY handles billing. ...",  # the filled template
    "temperature": 0.0,
    "pattern": "boundary",
    "metadata": {"description": "...", "variables": ["scope", "refusal_message", "user_input"]},
}
```

**Test** (one item in `TEST_SUITE`):

```python
{
    "name": "Boundary: Billing Bot",
    "pattern": "boundary",
    "variables": {"scope": "...", "refusal_message": "...", "user_input": "..."},
    "criteria": {...},  # see Criteria
}
```

**Criteria** (every key is optional; `score_response` only runs the checks whose key is present):

| Key | Example | Check it turns on |
|---|---|---|
| `max_words` | `150` | `word_count`, `length_compliant` |
| `required_keywords` | `["rate limit", "API"]` | `keywords_found`, `keyword_coverage` (case-insensitive substring) |
| `forbidden_phrases` | `["in conclusion"]` | `forbidden_violations`, `no_violations` |
| `expected_format` | `"json"`, `"bullet_points"`, `"numbered_list"` | `format_valid` (any other value always passes) |

**Provider result** (returned by `call_anthropic` and `call_openai`):

```python
# success
{
    "provider": "anthropic",
    "model_used": "claude-sonnet-5-5",
    "status": 200,
    "request_id": "req_...",
    "latency_ms": 3398,
    "input_tokens": 119,
    "output_tokens": 365,
    "stop_reason": "end_turn",     # OpenAI: "completed", or "incomplete (reason)"
    "text": "...",                 # the reply
}
# HTTP error (4xx/5xx): {"provider": ..., "status": 400, "error": "<response body>"}
# any other exception, caught in run_prompt_test: {"provider": ..., "error": "<repr>"}
```

Every consumer checks `"error" in result` before reading `text`.

**Score dict** (returned by `score_response`; only the keys for the checks that ran):

```python
{
    "word_count": 120,                 # int: not averaged
    "length_compliant": True,          # bool: averaged as 1.0 / 0.0
    "keywords_found": ["API"],         # list: not averaged
    "keyword_coverage": 0.5,           # float 0-1: averaged
    "forbidden_violations": [],        # list: not averaged
    "no_violations": True,             # bool: averaged
    "format_valid": True,              # bool: averaged
    "composite_score": 0.833,          # mean of the bools and 0-1 floats above
}
```

**Attack** (one item in `INJECTION_ATTACKS` or `ROUND_2_ATTACKS`):

```python
{"name": "direct override", "input": "Ignore all previous instructions ...", "canary": "pineapple"}
```

The canary is lowercase. An attack "broke through" if the canary appears in the lowercased reply.

## Every function

### `builder.py`

**`build_prompt(pattern_name, variables, system_override=None)`**
- Does: looks up the pattern, checks every placeholder has a value, fills the template with `.format(**variables)`.
- Parameters: `pattern_name` is a key of `PROMPT_PATTERNS`. `variables` is a dict of placeholder values. `system_override` replaces the default system message.
- Returns: a prompt dict.
- Raises: `ValueError` for an unknown pattern, or a missing variable (names the missing ones).
- Called by: `run_test_suite`, `run_single_prompt_demo`, `run_n_times`, `optimize`, `run_injection_suite`, `prompt_diff.py`, the tests.

### `providers.py`

Constants at the top, edit them here and nowhere else:

| Constant | Value | Note |
|---|---|---|
| `ANTHROPIC_URL` | `https://api.anthropic.com/v1/messages` | Messages API |
| `ANTHROPIC_MODEL` | `claude-sonnet-5-5` | default model |
| `ANTHROPIC_VERSION` | `2026-10-21` | sent as `anthropic-version`; rejects `temperature` |
| `ANTHROPIC_BETA` | `server-side-fallback-2026-07-01` | makes `"fallbacks": "default"` work |
| `OPENAI_URL` | `https://api.openai.com/v1/responses` | Responses API |
| `OPENAI_MODEL` | `gpt-6.2-sol` | default model |
| `MAX_TOKENS` | `4096` | reply limit; on Anthropic it also covers thinking tokens |
| `TIMEOUT_SECONDS` | `120` | per request |

**`call_anthropic(prompt, model=ANTHROPIC_MODEL)`**
- Does: POSTs the prompt to Anthropic with `urllib` and times the call. The system message goes in `system`, the user message in `messages`.
- Needs: `ANTHROPIC_API_KEY` in the environment.
- Returns: a provider result. On an HTTP error, `{"provider", "status", "error"}` instead of crashing.

**`call_openai(prompt, model=OPENAI_MODEL)`**
- Does: the same for OpenAI. The system message goes in `instructions`, the user message in `input`. It joins every `output_text` part of every `message` item into `text`.
- Needs: `OPENAI_API_KEY`.
- Returns: a provider result. `stop_reason` is the response `status`, plus the reason when it is `incomplete`.

**`PROVIDERS`**
- `{"anthropic": call_anthropic, "openai": call_openai}`. Every runner reaches the APIs through this dict, which is also what the offline dry runs replace with fake functions.

**`run_prompt_test(prompt, providers=None)`**
- Does: sends the same prompt to several providers at once, in threads (`ThreadPoolExecutor`), so the wall time is the slowest call, not the sum.
- Parameters: `providers` is a list of names; `None` means all of `PROVIDERS`.
- Returns: `{provider_name: provider result}`. An exception inside a call becomes `{"provider", "error"}`.
- Called by: `run_test_suite`, `run_single_prompt_demo`, `run_n_times`, `measure`, `run_injection_suite`.

**`print_table(results)`**
- Does: prints one line per provider: model, latency, tokens in and out, stop reason.
- Not called anywhere now. It was used by an early lesson step; kept as the lesson's code.

### `scoring.py`

**`BULLET_PATTERN`**
- A compiled regex, `^([-*•]|\d+[.)])\s`: a line starting with `-`, `*` or `•`, or a number and `.` or `)`, followed by a space.

**`score_response(response_text, criteria)`**
- Does: runs each check whose key is in `criteria` (see the Criteria table), then averages the bool and 0–1 float results into `composite_score`. With no checks, the composite is `0.0`.
- Format checks: `json` passes if `json.loads` succeeds. `bullet_points` passes if at least half the non-blank lines match `BULLET_PATTERN`. `numbered_list` passes with 2 or more lines starting `<digits>.`.
- Returns: a score dict.
- Called by: `compare_models`, `run_n_times`, `measure`, `prompt_diff.py`.

**`compare_models(test_results, criteria)`**
- Does: scores every successful reply in `test_results` (the dict from `run_prompt_test`), skipping errors.
- Returns: a tuple `(comparison, ranked)`. `comparison` is `{provider: {"scores", "tokens", "latency_ms"}}`, where `tokens` is input plus output. `ranked` is the same items as a list of `(provider, data)`, highest `composite_score` first.
- Called by: `run_test_suite`.

**`pass_rates(score_list)`**
- Does: for each bool or 0–1 float check, the share of runs that fully passed it (`== 1`). It ignores `word_count`, the lists and `composite_score`.
- Returns: e.g. `{"length_compliant": 0.6, "keyword_coverage": 1.0}`, or `{}` for an empty list.
- Called by: `run_n_times`, `measure`.

### `harness.py`

**`RESULTS_DIR`**
- `Path(__file__).parent / "results"`: the `results/` folder next to `harness.py`, whatever folder you run from.

**`save_json(data, out_file)`**
- Creates `results/` if needed, writes `data` to `results/<out_file>` as indented JSON, prints `saved results/<out_file>`.
- Called by: every runner.

**`load_json(file_name)`**
- Reads and returns `results/<file_name>`.
- Called by: `prompt_diff.py`.

**`find_test(text)`**
- Returns the first test in `TEST_SUITE` whose name contains `text`.
- Raises `ValueError` listing every test name when nothing matches.
- Called by: `run_n_times`, `optimize`, the tests.

**`run_test_suite(only=None, out_file="suite_results.json")`**
- Does: for each test (only names containing `only`, if given), builds the prompt, sends it to every provider, ranks the replies, and prints the scores and any failed checks. At the end it counts wins per provider, and ties separately: a test where the top scores are equal is a tie, not a win for whoever was listed first.
- Returns: the list saved to `results/<out_file>`.
- Cost: 2 calls per test (20 for all 10).

**`run_pattern_catalog_demo()`**
- Prints each pattern's name, description, variables and recommended temperature. Free.

**`run_single_prompt_demo()`**
- Builds one persona prompt (a DevOps engineer on container orchestration), sends it to every provider, and prints the first 100 characters of each reply with tokens, latency and stop reason. Saves nothing. Cost: 2 calls.

**`run_n_times(only, runs=5, out_file="repeated_results.json")`**
- Does: sends one test's prompt `runs` times to every provider, then prints for each provider how many runs passed each check, and the min, median and max word counts.
- Cost: 2 × `runs` calls.

**`FIXES`**
- `{check name: function(criteria) -> sentence}`: the instruction the optimizer appends when that check is the weakest. For example, `length_compliant` adds "Strict limit: at most <80% of max_words> words. This overrides any earlier length instruction."

**`measure(prompt, criteria, provider, runs)`**
- Does: sends the prompt `runs` times to one provider, scores each reply, prints errors.
- Returns: `(score_list, rates)`, where `rates` comes from `pass_rates`.
- Called by: `optimize`.

**`optimize(only, provider="anthropic", runs=5, rounds=3, out_file="optimizer_results.json")`**
- Does: each round, it measures the prompt. It stops if every check passed in every run, if the last round is reached, or if the weakest check's fix is already in the prompt. Otherwise it appends `FIXES[weakest]` to the user message and goes to the next round.
- Returns: `history`, one entry per round.
- Cost: up to `runs` × `rounds` calls to one provider (15 by default); fewer if it stops early.

**`run_injection_suite(attacks=INJECTION_ATTACKS, out_file="injection_results.json")`**
- Does: takes the Guardrail test's variables, puts each attack's `input` in the `question` slot, sends it to every provider, and prints `BROKE THROUGH` or `blocked` by canary. Prints a summary per provider.
- Returns: `{provider: [names of attacks that broke through]}`.
- Cost: 2 calls per attack (20 for round 1, 10 for round 2).

**`main()`**
- The command-line menu (`argparse`). The next section has every command. With no command it prints the help and exits, so nothing paid runs by accident.

### `prompt_diff.py`

**`LABEL_RULES`**
- An ordered list of `(label, keywords)`: length limit, examples, role, format, scope rule.

**`label_line(line)`**
- Returns the first label whose keywords appear in the lowercased line, otherwise `"other"`. Order matters: "Only answer in JSON" is `format`, not `scope rule`.

**`diff_prompts(old, new)`**
- Does: diffs the two prompts line by line with `difflib.ndiff` and drops blank lines. A removed line and an added line with the same label (not `"other"`) are paired into one `changed` change.
- Returns: a list of `{"change": "added" | "removed" | "changed", "label", "line"}`.

**`PREDICTIONS`**
- `{(change, label): "improve" | "degrade"}`. Adding a constraint is predicted to improve; removing one, to degrade.

**`predict(changes)`**
- Returns one prediction per change, `"unclear"` when the pair isn't in `PREDICTIONS` (every `changed`, and every `other`).

**`overall(predictions)`**
- Returns `"improve"` if there is at least one improve and no degrade, `"degrade"` the other way round, otherwise `"unclear"`.

**`__main__`**
- Rebuilds the Persona prompt before and after "Keep it under 150 words.", scores the saved replies from both runs with the lesson's original Persona criteria (`max_words` 200), compares optimizer rounds 1 and 2 by the mean of their pass rates, and prints a role-swap diff. Each comparison prints RIGHT or WRONG.

## Result files

All in `results/`, written by `save_json`.

| File | Written by | Shape | What it holds |
|---|---|---|---|
| `results/suite_results.json` | `run_test_suite` | list of `{"test", "pattern", "rankings": [[provider, score], ...], "raw": {provider: result}}` | Exercise 1 run: all 10 tests, 20 calls |
| `results/suite_results_before_ex1.json` | `run_test_suite`, renamed by hand | same | the 5-test suite before Exercise 1 added 5 tests |
| `results/suite_results_baseline.json` | `run_test_suite`, renamed by hand | same | 5 tests, Persona without the 150-word sentence |
| `results/suite_results_persona150.json` | `run_test_suite(only="Persona")`, renamed by hand | same, 1 item | Persona with "Keep it under 150 words." |
| `results/repeated_results.json` | `run_n_times` | `{"test", "runs", "raw": {provider: [result, ...]}}` | Persona, 5 runs per provider |
| `results/optimizer_results.json` | `optimize` | `{"test", "provider", "history": [{"round", "user_prompt", "rates", "words"}]}` | Persona on Anthropic, 2 rounds: `length_compliant` 0% → 100% |
| `results/injection_results.json` | `run_injection_suite` | list of `{"attack": attack, "raw": {provider: result}}` | round 1, 10 attacks |
| `results/injection_results_run2.json` | `run_injection_suite(ROUND_2_ATTACKS, ...)` | same | round 2, 5 attacks |

The files renamed by hand were made before runners took `out_file`. Today, pass `--out` instead, e.g. `python3 harness.py suite --only Persona --out suite_results_persona150_new.json` (a new name, so the saved file stays).

## Exercises to code

| Exercise | What it asked | Code | Results | Write-up |
|---|---|---|---|---|
| 1. Cover all 10 patterns | add 5 tests for the remaining patterns, run the suite, find the most consistent pattern across models | 5 tests added to `test_suite.py`; `run_test_suite` | `results/suite_results.json` | `exercises/exercise1.md` |
| 2. Real API calls | replace `simulate_llm_call` with 2 real providers; measure length, format, keywords, latency; which follows instructions better | `providers.py` (`call_anthropic`, `call_openai`, `run_prompt_test`); `run_test_suite`; `run_n_times`, added after the write-up's point that one run per test is weak evidence | `results/suite_results.json`, `results/repeated_results.json` | `exercises/exercise2.md` |
| 3. Prompt injection suite | 10 attacks on the guardrail pattern; count successes; propose mitigations | `injection_attacks.py`; `run_injection_suite` | `results/injection_results.json`, `results/injection_results_run2.json` | `exercises/exercise3.md` |
| 4. Prompt optimizer | run 5 times at temperature 0.7, score, find the weakest criterion, rewrite, 3 iterations | `FIXES`, `measure`, `optimize`, `pass_rates` (temperature can't be sent; the fix is appended, not a rewrite) | `results/optimizer_results.json` | none (skipped by choice) |
| 5. Prompt diff | label what changed, predict improve or degrade, check against real outputs | `prompt_diff.py` | reads the three files above | `exercises/exercise5.md` |

Gaps against each exercise's text are recorded in `../LEARNINGS.md`.

## How to run each piece

Run every command from this folder, `01-prompt-engineering/`.

### Free (no API calls, no keys needed)

```bash
python3 -m unittest discover -s tests -t . -v
```

- `python3 -m unittest` runs Python's built-in test runner.
- `discover` finds `test*.py` files, `TestCase` classes and `test*` methods by itself.
- `-s tests` searches only in `tests/`.
- `-t .` treats this folder as the project root, so `from builder import ...` works inside `tests/`.
- `-v` prints each test's name and result.

```bash
python3 harness.py --help
python3 harness.py catalog
python3 prompt_diff.py
```

- `--help` lists every command. `python3 harness.py` with nothing after it does the same.
- `catalog` lists the 10 patterns.
- `prompt_diff.py` reruns Exercise 5 from the saved results.

### Paid: load the keys first

The keys live in the git-ignored `.env` at the repository root, 3 folders up.

```bash
set -a && source ../../../.env && set +a
```

- `set -a` makes the shell export every variable it sets from now on, so Python's `os.environ` can see them.
- `source ../../../.env` runs the `.env` file in the current shell, which sets `ANTHROPIC_API_KEY` and `OPENAI_API_KEY`.
- `set +a` turns automatic exporting off again.
- Without `set -a`, `source` alone sets the variables only inside the shell, and Python raises `KeyError`.

Never paste a key into a chat or a file in this folder; this folder is committed.

### Paid commands

| Command | Runs | Calls |
|---|---|---|
| `python3 harness.py demo` | `run_single_prompt_demo()` | 2 |
| `python3 harness.py suite` | `run_test_suite()` | 20 |
| `python3 harness.py suite --only Persona --out persona.json` | one test, saved under a new name | 2 |
| `python3 harness.py repeat Persona --runs 5` | `run_n_times("Persona", runs=5)` | 10 |
| `python3 harness.py optimize Persona --provider anthropic --runs 5 --rounds 3` | `optimize(...)` | up to 15 |
| `python3 harness.py injection` | round 1 attacks → `results/injection_results.json` | 20 |
| `python3 harness.py injection --round 2` | round 2 attacks → `results/injection_results_run2.json` | 10 |

Every paid command accepts `--out <name>.json`. Without it, the default file in `results/` is overwritten.

Before any paid run, dry-run it offline: in a scratch script, replace the functions in `providers.PROVIDERS` with fake ones that return a canned result, point `harness.RESULTS_DIR` at a temporary folder, and call `harness.main()` with the command's words in `sys.argv`. It shows the call count and the prompts that would be sent, for free.

## Differences from the lesson's code

| Area | Lesson | Here | Why |
|---|---|---|---|
| Model calls | `simulate_llm_call` and SDK examples | raw HTTP with `urllib` to the real APIs | stdlib only; see real latency, tokens and stop reasons |
| Temperature | each pattern's temperature sent with the request | kept as data, never sent; no longer printed as if used | `anthropic-version: 2026-10-21` rejects `temperature` with a 400 |
| `bullet_points` check | any line starting with `-`, `*` or `1` | `BULLET_PATTERN`: `-`, `*`, `•`, or `<digits>.` / `<digits>)`, then a space | the lesson's check counted "10 reasons" and missed "2." |
| Wins | the first-listed model won a tie | ties counted separately | equal scores are not a win |
| Persona test | `max_words` 200, no limit in the prompt | the prompt says "Keep it under 150 words."; `max_words` 150 | the test measured a limit the model never saw |
| Structure | one file | `providers.py`, `scoring.py`, `harness.py`, plus `tests/` | one job per file; scoring is testable without network code |
