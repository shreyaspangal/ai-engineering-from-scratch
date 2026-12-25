import difflib

LABEL_RULES = [
    ("length limit", ["words", "sentences", "short", "concise"]),
    ("examples", ["example", "input:", "output:"]),
    ("role", ["you are", "act as"]),
    ("format", ["json", "bullet", "table", "format"]),
    ("scope rule", ["only", "never", "do not"]),
]


def label_line(line):
    """
    Assigns labels to a line based on the presence of specific keywords.
    """
    text = line.lower()
    for label, words in LABEL_RULES:
        if any(word in text for word in words):
            return label
    return "other"


def diff_prompts(old, new):
    """
    Compare two prompt strings and return labelled changes.
    """
    old_lines = old.splitlines()
    new_lines = new.splitlines()

    added = []
    removed = []

    for line in difflib.ndiff(old_lines, new_lines):
        if line.startswith("+ "):
            added.append(line[2:])
        elif line.startswith("- "):
            removed.append(line[2:])

    added = [line for line in added if line.strip()]
    removed = [line for line in removed if line.strip()]

    changes = []
    for line in removed:
        label = label_line(line)
        match = None
        if label != "other":
            match = next((a for a in added if label_line(a) == label), None)
        if match:
            added.remove(match)
            changes.append({"change": "changed", "label": label, "line": f"{line} -> {match}"})
        else:
            changes.append({"change": "removed", "label": label, "line": line})
    for line in added:
        changes.append({"change": "added", "label": label_line(line), "line": line})
    return changes


PREDICTIONS = {
    ("added", "length limit"): "improve",
    ("removed", "length limit"): "degrade",
    ("added", "examples"): "improve",
    ("removed", "examples"): "degrade",
    ("added", "format"): "improve",
    ("removed", "format"): "degrade",
    ("added", "scope rule"): "improve",
    ("removed", "scope rule"): "degrade",
    ("added", "role"): "improve",
    ("removed", "role"): "degrade",
}


def predict(changes):
    predictions = []
    for c in changes:
        key = (c["change"], c["label"])
        predictions.append(PREDICTIONS.get(key, "unclear"))
    return predictions


def overall(predictions):
    if "improve" in predictions and "degrade" not in predictions:
        return "improve"
    if "degrade" in predictions and "improve" not in predictions:
        return "degrade"
    return "unclear"


if __name__ == "__main__":
    import statistics

    from builder import build_prompt
    from harness import load_json
    from scoring import score_response

    def show(title, old, new, before, after):
        print(f"\n=== {title}")
        changes = diff_prompts(old, new)
        predictions = predict(changes)
        for c, p in zip(changes, predictions):
            print(f"  {c['change']:<8} {c['label']:<13} -> {p}")
        guess = overall(predictions)
        if after > before:
            actual = "improve"
        elif after < before:
            actual = "degrade"
        else:
            actual = "no change"
        result = "RIGHT" if guess == actual else "WRONG"
        print(f"  predicted: {guess} | score {before:.3f} -> {after:.3f} = {actual} | {result}")

    persona = {
        "role": "a senior technical writer at Stripe",
        "experience": "10 years of API documentation experience",
        "style": "precise, concise, and example-driven",
        "priority": "clarity over comprehensiveness",
        "task": "Explain what an API rate limit is and why it exists.",
    }
    old = build_prompt("persona", persona)["user"]
    new = build_prompt(
        "persona", {**persona, "task": persona["task"] + " Keep it under 150 words."}
    )["user"]

    # The lesson's original Persona criteria, used for both runs so the scores are comparable.
    criteria = {
        "max_words": 200,
        "required_keywords": ["rate limit", "API", "requests"],
        "forbidden_phrases": ["in conclusion", "it is important to note"],
    }

    def persona_score(file, model):
        data = load_json(file)
        test = [t for t in data if t["test"].startswith("Persona")][0]
        return score_response(test["raw"][model]["text"], criteria)["composite_score"]

    for model in ("anthropic", "openai"):
        show(
            f"Persona, {model}",
            old,
            new,
            persona_score("suite_results_baseline.json", model),
            persona_score("suite_results_persona150.json", model),
        )

    # The optimizer saved pass rates per check; their average is the round's score.
    history = load_json("optimizer_results.json")["history"]
    show(
        "Optimizer round 1 -> 2",
        history[0]["user_prompt"],
        history[1]["user_prompt"],
        statistics.mean(history[0]["rates"].values()),
        statistics.mean(history[1]["rates"].values()),
    )

    # A changed role, to check that a role swap is reported as one change.
    print("\n=== Role swap (no saved outputs, diff only)")
    print(" ", diff_prompts("You are a pirate.\nExplain APIs.", "You are a teacher.\nExplain APIs."))
