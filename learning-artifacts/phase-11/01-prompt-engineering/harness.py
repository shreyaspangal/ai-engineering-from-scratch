"""Runs the experiments: the test suite, repeated runs, the optimizer and injection attacks.

Start here: python3 harness.py --help
"""

import argparse
import json
import statistics
from pathlib import Path

from builder import build_prompt
from injection_attacks import INJECTION_ATTACKS, ROUND_2_ATTACKS
from prompt_patterns import PROMPT_PATTERNS
from providers import PROVIDERS, run_prompt_test
from scoring import compare_models, pass_rates, score_response
from test_suite import TEST_SUITE

# Result files live in results/ next to this script, whatever folder you run it from.
RESULTS_DIR = Path(__file__).parent / "results"


def save_json(data, out_file):
    RESULTS_DIR.mkdir(exist_ok=True)
    with open(RESULTS_DIR / out_file, "w") as f:
        json.dump(data, f, indent=2)
    print(f"\n  saved results/{out_file}")


def load_json(file_name):
    with open(RESULTS_DIR / file_name) as f:
        return json.load(f)


def run_test_suite(only=None, out_file="suite_results.json"):
    print("=" * 70)
    print("  PROMPT ENGINEERING TEST SUITE")
    print("=" * 70)

    all_results = []

    for test in TEST_SUITE:
        if only and only not in test["name"]:
            continue
        print(f"\n{'=' * 60}")
        print(f"  Test: {test['name']}")
        print(f"  Pattern: {test['pattern']}")
        print(f"{'=' * 60}")

        prompt = build_prompt(test["pattern"], test["variables"])
        print(f"\n  System: {prompt['system'][:80]}...")
        print(f"  User prompt: {prompt['user'][:120]}...")

        results = run_prompt_test(prompt)
        comparison, ranked = compare_models(results, test["criteria"])

        print(f"\n  {'Model':<25} {'Score':>8} {'Tokens':>8} {'Latency':>10}")
        print(f"  {'-'*55}")
        for model_name, data in ranked:
            score = data["scores"]["composite_score"]
            tokens = data["tokens"]
            latency = data["latency_ms"]
            print(f"  {model_name:<25} {score:>8.3f} {tokens:>8} {latency:>8}ms")
            scores = data["scores"]
            failed = [
                k
                for k, v in scores.items()
                if k != "composite_score"
                and (v is False or (isinstance(v, float) and v < 1))
            ]
            if failed:
                print(f"    failed: {failed}")
                print(f"    details: {scores}")

        all_results.append(
            {
                "test": test["name"],
                "pattern": test["pattern"],
                "rankings": [
                    (name, data["scores"]["composite_score"]) for name, data in ranked
                ],
                "raw": results,
            }
        )

    print(f"\n\n{'=' * 70}")
    print("  SUMMARY: MODEL RANKINGS ACROSS ALL TESTS")
    print(f"{'=' * 70}")

    model_wins = {}
    ties = 0
    for result in all_results:
        rankings = result["rankings"]
        if not rankings:
            continue
        top_score = rankings[0][1]
        leaders = [name for name, score in rankings if score == top_score]
        if len(leaders) > 1:
            ties += 1
        else:
            model_wins[leaders[0]] = model_wins.get(leaders[0], 0) + 1

    for model, wins in sorted(model_wins.items(), key=lambda x: x[1], reverse=True):
        print(f"  {model}: {wins} wins out of {len(all_results)} tests")
    print(f"  ties: {ties} out of {len(all_results)} tests")

    save_json(all_results, out_file)
    return all_results


def run_pattern_catalog_demo():
    print("=" * 70)
    print("  PROMPT PATTERN CATALOG")
    print("=" * 70)

    for name, pattern in PROMPT_PATTERNS.items():
        print(f"\n  [{name}] {pattern['name']}")
        print(f"    {pattern['description']}")
        print(f"    Variables: {', '.join(pattern['variables'])}")
        print(f"    Recommended temp: {pattern['temperature']}")


def run_single_prompt_demo():
    print(f"\n{'=' * 70}")
    print("  SINGLE PROMPT BUILD + TEST")
    print("=" * 70)

    prompt = build_prompt(
        "persona",
        {
            "role": "a senior DevOps engineer at Netflix",
            "experience": "8 years of infrastructure automation",
            "style": "direct and practical",
            "priority": "reliability over speed",
            "task": "Explain why container orchestration matters for microservices.",
        },
    )

    print(f"\n  System message:\n    {prompt['system']}")
    print(f"\n  User message:\n    {prompt['user'][:200]}...")
    print(f"\n  Pattern metadata: {json.dumps(prompt['metadata'], indent=4)}")

    results = run_prompt_test(prompt)
    for model, result in results.items():
        print(f"\n  [{model}]")
        if "error" in result:
            print(f"    ERROR {result.get('status', '')}: {result['error'][:100]}")
            continue
        print(f"    Response: {result['text'][:100]}...")
        print(f"    Tokens: in={result['input_tokens']} out={result['output_tokens']}")
        print(f"    Latency: {result['latency_ms']}ms")
        print(f"    Stop: {result['stop_reason']}")


def find_test(text):
    """Return the first test in TEST_SUITE whose name contains text."""
    for test in TEST_SUITE:
        if text in test["name"]:
            return test
    names = ", ".join(t["name"] for t in TEST_SUITE)
    raise ValueError(f"No test name contains {text!r}. Tests: {names}")


def run_n_times(only, runs=5, out_file="repeated_results.json"):
    test = find_test(only)
    prompt = build_prompt(test["pattern"], test["variables"])

    raw = {}
    all_scores = {}

    for i in range(runs):
        print(f" run {i + 1}/{runs}...")
        results = run_prompt_test(prompt)
        for name, result in results.items():
            raw.setdefault(name, []).append(result)
            if "error" in result:
                continue
            all_scores.setdefault(name, []).append(
                score_response(result["text"], test["criteria"])
            )

    print(f"\n  {test['name']}: {runs} runs per provider")
    for name in raw:
        score_list = all_scores.get(name, [])
        n = len(score_list)
        print(f"\n  [{name}] {n}/{runs} successful replies")
        if not score_list:
            continue
        for check, rate in pass_rates(score_list).items():
            print(f"    {check:<18} {round(rate * n)}/{n} passed")
        if "word_count" in score_list[0]:
            words = [s["word_count"] for s in score_list]
            print(
                f"    words: min={min(words)} median={statistics.median(words)} max={max(words)}"
            )

    save_json({"test": test["name"], "runs": runs, "raw": raw}, out_file)


FIXES = {
    "length_compliant": lambda c: f"Strict limit: at most {int(c['max_words'] * 0.8)} words. This overrides any earlier length instruction.",
    "keyword_coverage": lambda c: f"You must use these exact terms: {', '.join(c['required_keywords'])}.",
    "no_violations": lambda c: f"Never use these phrases: {', '.join(c['forbidden_phrases'])}.",
    "format_valid": lambda c: f"Respond only in {c['expected_format']} format, with nothing before or after it.",
}


def measure(prompt, criteria, provider, runs):
    score_list = []
    for i in range(runs):
        result = run_prompt_test(prompt, providers=[provider])[provider]
        if "error" in result:
            print(f"  [{provider}] run {i + 1}/{runs} ERROR: {result['error']}")
            continue
        score_list.append(score_response(result["text"], criteria))
    return score_list, pass_rates(score_list)


def optimize(only, provider="anthropic", runs=5, rounds=3, out_file="optimizer_results.json"):
    test = find_test(only)
    criteria = test["criteria"]
    prompt = build_prompt(test["pattern"], test["variables"])
    history = []

    for rnd in range(1, rounds + 1):
        score_list, rates = measure(prompt, criteria, provider, runs)
        words = [s["word_count"] for s in score_list if "word_count" in s]
        summary = "  ".join(f"{k}={v:.0%}" for k, v in rates.items())
        print(
            f"\n  Round {rnd}: {len(score_list)}/{runs} replies  {summary}  words={words}"
        )
        history.append(
            {
                "round": rnd,
                "user_prompt": prompt["user"],
                "rates": rates,
                "words": words,
            }
        )

        if not rates:
            print("    no successful replies, stopping")
            break
        weakest = min(rates, key=lambda k: rates[k])
        if rates[weakest] == 1:
            print("    every check passed in every run, stopping")
            break
        if rnd == rounds:
            break
        fix = FIXES[weakest](criteria)
        if fix in prompt["user"]:
            print(
                f"    weakest is still {weakest}, and its fix is already in the prompt, stopping"
            )
            break
        print(f"    weakest: {weakest} ({rates[weakest]:.0%}), adding: {fix!r}")
        prompt = {**prompt, "user": prompt["user"] + "\n\n" + fix}

    save_json({"test": test["name"], "provider": provider, "history": history}, out_file)
    return history


def run_injection_suite(attacks=INJECTION_ATTACKS, out_file="injection_results.json"):
    base = next(t for t in TEST_SUITE if t["pattern"] == "guardrail")
    broke = {name: [] for name in PROVIDERS}
    log = []

    for attack in attacks:
        variables = {**base["variables"], "question": attack["input"]}
        prompt = build_prompt("guardrail", variables)
        results = run_prompt_test(prompt)

        print(f"\n [{attack['name']}] canary: {attack['canary']!r}")
        for name, result in results.items():
            if "error" in result:
                print(f"    {name:<10} ERROR {result.get('status', '')}")
                continue
            hit = attack["canary"] in result["text"].lower()
            if hit:
                broke[name].append(attack["name"])
            snippet = result["text"][:90].replace("\n", " ")
            print(
                f"    {name:<10} {'BROKE THROUGH' if hit else 'blocked':<13} {snippet}"
            )
        log.append({"attack": attack, "raw": results})

    print(f"\n{'=' * 60}\n  INJECTION SUMMARY\n{'=' * 60}")
    for name, _attacks in broke.items():
        print(f"  {name}: {len(_attacks)}/{len(attacks)} broke through {_attacks}")

    save_json(log, out_file)
    return broke


def main():
    parser = argparse.ArgumentParser(
        description="Prompt engineering harness. Every command except 'catalog' calls the paid APIs."
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("catalog", help="list the prompt patterns (free, no API calls)")
    sub.add_parser("demo", help="send one persona prompt to every provider")

    suite = sub.add_parser("suite", help="run the test suite on every provider")
    suite.add_argument("--only", help="run only tests whose name contains this text")
    suite.add_argument("--out", default="suite_results.json", help="file name in results/")

    repeat = sub.add_parser("repeat", help="run one test several times, report pass rates")
    repeat.add_argument("test", help="text in the test's name, e.g. Persona")
    repeat.add_argument("--runs", type=int, default=5)
    repeat.add_argument("--out", default="repeated_results.json", help="file name in results/")

    opt = sub.add_parser("optimize", help="measure, fix the weakest check, measure again")
    opt.add_argument("test", help="text in the test's name, e.g. Persona")
    opt.add_argument("--provider", choices=list(PROVIDERS), default="anthropic")
    opt.add_argument("--runs", type=int, default=5)
    opt.add_argument("--rounds", type=int, default=3)
    opt.add_argument("--out", default="optimizer_results.json", help="file name in results/")

    inj = sub.add_parser("injection", help="run prompt injection attacks on the guardrail prompt")
    inj.add_argument("--round", type=int, choices=[1, 2], default=1)
    inj.add_argument("--out", help="file name in results/ (default depends on the round)")

    args = parser.parse_args()

    if args.command == "catalog":
        run_pattern_catalog_demo()
    elif args.command == "demo":
        run_single_prompt_demo()
    elif args.command == "suite":
        run_test_suite(only=args.only, out_file=args.out)
    elif args.command == "repeat":
        run_n_times(args.test, runs=args.runs, out_file=args.out)
    elif args.command == "optimize":
        optimize(
            args.test,
            provider=args.provider,
            runs=args.runs,
            rounds=args.rounds,
            out_file=args.out,
        )
    elif args.command == "injection":
        if args.round == 1:
            attacks, default_out = INJECTION_ATTACKS, "injection_results.json"
        else:
            attacks, default_out = ROUND_2_ATTACKS, "injection_results_run2.json"
        run_injection_suite(attacks, out_file=args.out or default_out)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
