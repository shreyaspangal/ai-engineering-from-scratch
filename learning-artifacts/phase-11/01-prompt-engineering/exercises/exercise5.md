# Exercise 5: Prompt Diff Tool

> Create a "prompt diff" tool. Given two versions of a prompt, identify what changed (added constraints, removed examples, changed role, modified format) and predict whether the change will improve or degrade output quality. Test your predictions against actual outputs.

Code: `prompt_diff.py`. Run with `python3 prompt_diff.py`. No API calls: the test uses outputs saved by earlier exercises.

## How it works

**1. Identify what changed.**
- `difflib.ndiff` compares the two prompts line by line, and returns the added and removed lines. Blank lines are skipped.
- `label_line` labels each line by keyword. The first rule that matches wins:

| Label | Keywords |
|---|---|
| length limit (a constraint) | words, sentences, short, concise |
| examples | example, input:, output: |
| role | you are, act as |
| format | json, bullet, table, format |
| scope rule (a constraint) | only, never, do not |

- A removed line and an added line with the same label become one **changed** change, such as a changed role. Lines labelled "other" are never paired.

**2. Predict the effect on quality.**
- Adding a length limit, examples, a format, a scope rule or a role predicts **improve**. Removing one predicts **degrade**. Anything else, including a changed line, is **unclear**.
- `overall` combines a prompt's predictions: improve if at least one says improve and none says degrade, degrade the other way round, otherwise unclear.

**3. Test against actual outputs.**
- Quality is the lesson's `composite_score`.
- Persona: both saved replies are scored with the lesson's original criteria (max 200 words, keywords "rate limit", "API" and "requests", no filler phrases). The criteria are the same before and after, so the scores are comparable.
- Optimizer: the score is the average of the saved pass rates for each round (5 runs each).

## Test data

| Pair | Prompt change | Saved outputs |
|---|---|---|
| Persona | "Keep it under 150 words." added to the task | `results/suite_results_baseline.json` (before), `results/suite_results_persona150.json` (after) |
| Optimizer | "Strict limit: at most 80 words…" line added | `results/optimizer_results.json`, rounds 1 and 2 |

## Results

| Pair | Changes found | Predicted | Score before → after | Actual | |
|---|---|---|---|---|---|
| Persona, Sonnet | removed other, added length limit | improve | 0.667 → 1.000 | improve | right |
| Persona, Sol | removed other, added length limit | improve | 1.000 → 1.000 | no change | wrong |
| Optimizer, Sonnet | added length limit | improve | 0.667 → 1.000 | improve | right |

**2 of 3 predictions were right.**

A role swap with no saved outputs ("You are a pirate." → "You are a teacher.") was reported as one change, `changed role`, so the change-type detection works.

## Findings

1. **A constraint improves quality only if the old output was breaking it.** Sonnet's 267-word reply failed the 200-word limit, so adding a limit raised its score. Sol's 93-word reply already passed, so nothing changed. The tool reads only the prompts, so it can't tell these two cases apart.
2. **A prompt diff is a cheap first filter, not a replacement for running tests.** It is instant and free, and it points to changes worth testing. The final verdict needs real outputs.
3. **Editing a line shows up as two changes.** Adding a sentence to the task line was reported as "removed other" plus "added length limit", because `difflib` sees an edited line as the old line removed and the new line added.

## Limitations

- Only one kind of change (adding a length limit) has real outputs to test against. The predictions for examples, role, format and scope rules are untested.
- The labels come from keywords and match substrings, so a line can get the wrong label. "sentences" also matches inside longer words.
- The step 6 check is written for these two saved experiments. A reusable version would save each prompt next to its outputs.

## Possible improvements

- Use the old output: predict "no change" when the old reply already meets the constraint being added.
- Pair an edited line into one "changed" change by text similarity (`difflib.SequenceMatcher`), not only by matching labels.
- Run before-and-after tests for the other labels, to check their predictions.
