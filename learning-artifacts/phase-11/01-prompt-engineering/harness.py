import json
import os
import statistics
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from builder import build_prompt
from injection_attacks import INJECTION_ATTACKS, ROUND_2_ATTACKS
from prompt_patterns import PROMPT_PATTERNS
from test_suite import TEST_SUITE


def call_anthropic(prompt, model="claude-sonnet-5-5"):
    body = {
        "model": model,
        "max_tokens": 4096,
        "system": prompt["system"],
        "messages": [{"role": "user", "content": prompt["user"]}],
        "fallbacks": "default",
    }
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(body).encode(),
        headers={
            "content-type": "application/json",
            "x-api-key": os.environ["ANTHROPIC_API_KEY"],
            "anthropic-version": "2026-10-21",
            "anthropic-beta": "server-side-fallback-2026-07-01",
        },
        method="POST",
    )
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.load(resp)
            status = resp.status
            request_id = resp.headers.get("request-id")
    except urllib.error.HTTPError as e:
        return {"provider": "anthropic", "status": e.code, "error": e.read().decode()}
    latency_ms = round((time.perf_counter() - start) * 1000)

    usage = data.get("usage") or {}
    text = "".join(b["text"] for b in data["content"] if b["type"] == "text")
    return {
        "provider": "anthropic",
        "model_used": data["model"],
        "status": status,
        "request_id": request_id,
        "latency_ms": latency_ms,
        "input_tokens": usage.get("input_tokens", 0),
        "output_tokens": usage.get("output_tokens", 0),
        "stop_reason": data["stop_reason"],
        "text": text,
    }


def call_openai(prompt, model="gpt-6.2-sol"):
    body = {
        "model": model,
        "instructions": prompt["system"],
        "input": prompt["user"],
        "max_output_tokens": 4096,
    }
    req = urllib.request.Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(body).encode(),
        headers={
            "content-type": "application/json",
            "authorization": f"Bearer {os.environ['OPENAI_API_KEY']}",
        },
        method="POST",
    )
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.load(resp)
            status = resp.status
            request_id = resp.headers.get("x-request-id")
    except urllib.error.HTTPError as e:
        return {"provider": "openai", "status": e.code, "error": e.read().decode()}
    latency_ms = round((time.perf_counter() - start) * 1000)

    text = "".join(
        part["text"]
        for item in data["output"]
        if item["type"] == "message"
        for part in item["content"]
        if part["type"] == "output_text"
    )
    usage = data.get("usage") or {}
    stop_reason = data.get("status")
    if stop_reason == "incomplete":
        stop_reason += f" ({data.get('incomplete_details', {}).get('reason')})"

    return {
        "provider": "openai",
        "model_used": data["model"],
        "status": status,
        "request_id": request_id,
        "latency_ms": latency_ms,
        "input_tokens": usage.get("input_tokens", 0),
        "output_tokens": usage.get("output_tokens", 0),
        "stop_reason": stop_reason,
        "text": text,
    }


PROVIDERS = {
    "anthropic": call_anthropic,
    "openai": call_openai,
}


def run_prompt_test(prompt, providers=None):
    if providers is None:
        providers = list(PROVIDERS)
    results = {}
    with ThreadPoolExecutor(max_workers=len(providers)) as pool:
        futures = {name: pool.submit(PROVIDERS[name], prompt) for name in providers}
        for name, future in futures.items():
            try:
                results[name] = future.result()
            except Exception as e:
                results[name] = {"provider": name, "error": repr(e)}
    return results


def print_table(results):
    print(f"{'provider':<10} {'model':<20} {'ms':>6} {'in':>5} {'out':>5}  stop")
    for r in results.values():
        if "error" in r:
            print(f"{r['provider']:<10} ERROR {r.get('status', '')}: {r['error'][:80]}")
        else:
            print(
                f"{r['provider']:<10} {r['model_used']:<20} {r['latency_ms']:>6} "
                f"{r['input_tokens']:>5} {r['output_tokens']:>5}  {r['stop_reason']}"
            )


criteria = {
    "max_words": 80,
    "expected_format": "bullet_points",
    "required_keywords": ["iterable", "for"],
    "forbidden_phrases": ["in conclusion", "it is important to note"],
}


def score_response(response_text, criteria):
    scores = {}

    if "max_words" in criteria:
        word_count = len(response_text.split())
        scores["word_count"] = word_count
        scores["length_compliant"] = word_count <= criteria["max_words"]

    if "required_keywords" in criteria:
        found = [
            kw
            for kw in criteria["required_keywords"]
            if kw.lower() in response_text.lower()
        ]
        scores["keywords_found"] = found
        scores["keyword_coverage"] = (
            len(found) / len(criteria["required_keywords"])
            if criteria["required_keywords"]
            else 1.0
        )

    if "forbidden_phrases" in criteria:
        violations = [
            fp
            for fp in criteria["forbidden_phrases"]
            if fp.lower() in response_text.lower()
        ]
        scores["forbidden_violations"] = violations
        scores["no_violations"] = len(violations) == 0

    if "expected_format" in criteria:
        fmt = criteria["expected_format"]
        if fmt == "json":
            try:
                json.loads(response_text)
                scores["format_valid"] = True
            except (json.JSONDecodeError, TypeError):
                scores["format_valid"] = False
        elif fmt == "bullet_points":
            lines = [l.strip() for l in response_text.split("\n") if l.strip()]
            bullet_lines = [
                l
                for l in lines
                if l.startswith("-") or l.startswith("*") or l.startswith("1")
            ]
            scores["format_valid"] = len(bullet_lines) >= len(lines) * 0.5
        elif fmt == "numbered_list":
            import re

            numbered = re.findall(r"^\d+\.", response_text, re.MULTILINE)
            scores["format_valid"] = len(numbered) >= 2
        else:
            scores["format_valid"] = True

    total = 0
    count = 0
    for key, value in scores.items():
        if isinstance(value, bool):
            total += 1.0 if value else 0.0
            count += 1
        elif isinstance(value, float) and 0 <= value <= 1:
            total += value
            count += 1

    scores["composite_score"] = round(total / count, 3) if count > 0 else 0.0
    return scores


def compare_models(test_results, criteria):
    comparison = {}
    for model_name, result in test_results.items():
        if "error" in result:
            continue
        scores = score_response(result["text"], criteria)
        comparison[model_name] = {
            "scores": scores,
            "tokens": result["input_tokens"] + result["output_tokens"],
            "latency_ms": result["latency_ms"],
        }

    ranked = sorted(
        comparison.items(),
        key=lambda x: x[1]["scores"]["composite_score"],
        reverse=True,
    )
    return comparison, ranked


def run_test_suite(only=None):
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
        print(f"  Temperature: {prompt['temperature']}")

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

    with open("suite_results.json", "w") as f:
        json.dump(all_results, f, indent=2)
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
    print(f"\n  Temperature: {prompt['temperature']}")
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


def run_n_times(only, runs=5):
    test = next(t for t in TEST_SUITE if only in t["name"])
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
        for check, first in score_list[0].items():
            if check == "composite_score" or not isinstance(first, (bool, float)):
                continue
            passes = sum(1 for s in score_list if s[check] == 1)
            print(f"    {check:<18} {passes}/{n} passed")
        if "word_count" in score_list[0]:
            words = [s["word_count"] for s in score_list]
            print(
                f"    words: min={min(words)} median={statistics.median(words)} max={max(words)}"
            )

    with open("repeated_results.json", "w") as f:
        json.dump({"test": test["name"], "runs": runs, "raw": raw}, f, indent=2)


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
    rates = {}
    if score_list:
        for check, first in score_list[0].items():
            if check != "composite_score" and isinstance(first, (bool, float)):
                rates[check] = sum(1 for s in score_list if s[check] == 1) / len(
                    score_list
                )
    return score_list, rates


def optimize(only, provider="anthropic", runs=5, rounds=3):
    test = next(t for t in TEST_SUITE if only in t["name"])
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

    with open("optimizer_results.json", "w") as f:
        json.dump(
            {"test": test["name"], "provider": provider, "history": history},
            f,
            indent=2,
        )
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

    with open(out_file, "w") as f:
        json.dump(log, f, indent=2)
    return broke


if __name__ == "__main__":
    # p = build_prompt(
    #     "persona",
    #     {
    #         "role": "a senior Python developer",
    #         "experience": "10 years of backend work",
    #         "style": "concise",
    #         "priority": "readability",
    #         "task": "In 3 bullet points, explain what a list comprehension is.",
    #     },
    # )
    # result = call_gemini(p)
    # print(json.dumps(result, indent=2))

    # start = time.perf_counter()
    # results = run_prompt_test(p, providers=["anthropic", "openai"])
    # print_table(results)
    # print(f"\nTotal wall time: {round((time.perf_counter() - start) * 1000)} ms")

    # for name, r in results.items():
    #     if "error" in r:
    #         continue
    #     print(name, score_response(r["text"], criteria))

    # run_pattern_catalog_demo()
    # run_single_prompt_demo()
    run_test_suite()

    # run_n_times("Persona", runs=5)

    # optimize("Persona")

    # run_injection_suite(ROUND_2_ATTACKS, "injection_results_run2.json")
