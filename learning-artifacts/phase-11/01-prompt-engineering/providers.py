"""Calls the model APIs over HTTP. Every function here that sends a request costs money."""

import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

# API settings. Change a model, version or limit here, in one place.
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_MODEL = "claude-sonnet-5-5"
ANTHROPIC_VERSION = "2026-10-21"
ANTHROPIC_BETA = "server-side-fallback-2026-07-01"  # enables "fallbacks"
OPENAI_URL = "https://api.openai.com/v1/responses"
OPENAI_MODEL = "gpt-6.2-sol"
MAX_TOKENS = 4096  # reply limit; on Anthropic it also covers thinking tokens
TIMEOUT_SECONDS = 120


def call_anthropic(prompt, model=ANTHROPIC_MODEL):
    body = {
        "model": model,
        "max_tokens": MAX_TOKENS,
        "system": prompt["system"],
        "messages": [{"role": "user", "content": prompt["user"]}],
        "fallbacks": "default",
    }
    req = urllib.request.Request(
        ANTHROPIC_URL,
        data=json.dumps(body).encode(),
        headers={
            "content-type": "application/json",
            "x-api-key": os.environ["ANTHROPIC_API_KEY"],
            "anthropic-version": ANTHROPIC_VERSION,
            "anthropic-beta": ANTHROPIC_BETA,
        },
        method="POST",
    )
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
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


def call_openai(prompt, model=OPENAI_MODEL):
    body = {
        "model": model,
        "instructions": prompt["system"],
        "input": prompt["user"],
        "max_output_tokens": MAX_TOKENS,
    }
    req = urllib.request.Request(
        OPENAI_URL,
        data=json.dumps(body).encode(),
        headers={
            "content-type": "application/json",
            "authorization": f"Bearer {os.environ['OPENAI_API_KEY']}",
        },
        method="POST",
    )
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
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
