"""Claude client for AI edit and Command Mode.

Calls Claude Haiku through Amazon Bedrock with the user's own AWS profile, so
dictated text goes to their AWS account and no API key is stored. Nothing in
this module runs unless the user turns AI edit on or uses Command Mode.

Every failure (no credentials, timeout, refusal, network) raises LLMError;
callers fall back to the rule-based text and never lose a dictation.
"""

from __future__ import annotations

import threading
import time

DEFAULT_MODEL = "us.anthropic.claude-haiku-5-5"
DEFAULT_REGION = "us-east-1"


class LLMError(RuntimeError):
    pass


_lock = threading.Lock()
_client = None
_client_key: tuple | None = None
# time.monotonic() of the last successful request. The first request after a
# while is slow (AWS credentials are fetched, the connection is opened:
# ~3.7 s vs ~0.6 s measured 2026-12-05), so callers warm up ahead of need.
last_success = 0.0
WARM_SECONDS = 240.0


def _get_client(profile: str | None, region: str):
    """One client per (profile, region), reused so requests share a warm
    connection and cached AWS credentials."""
    global _client, _client_key
    key = (profile, region)
    with _lock:
        if _client is None or _client_key != key:
            from anthropic import AnthropicBedrock

            # max_retries=0: a dictation waits on this call, and the caller's
            # fallback is better than a slow retry.
            _client = AnthropicBedrock(aws_profile=profile, aws_region=region, max_retries=0)
            _client_key = key
        return _client


def complete(
    system: str,
    user: str,
    *,
    max_tokens: int,
    timeout: float,
    model: str = DEFAULT_MODEL,
    profile: str | None = None,
    region: str = DEFAULT_REGION,
) -> str:
    """One request, one text answer. Raises LLMError on any failure."""
    import anthropic

    try:
        client = _get_client(profile, region)
        response = client.with_options(timeout=timeout).messages.create(
            model=model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
            # Editing a sentence needs no deliberation; latency matters.
            thinking={"type": "disabled"},
            output_config={"effort": "low"},
        )
    except anthropic.APITimeoutError as e:
        raise LLMError(f"timed out after {timeout:.0f}s") from e
    except anthropic.APIConnectionError as e:
        raise LLMError(f"network error: {e}") from e
    except anthropic.APIStatusError as e:
        raise LLMError(f"API error {e.status_code}: {e.message}") from e
    except Exception as e:
        # botocore credential errors (expired login, missing profile) land here.
        raise LLMError(f"{type(e).__name__}: {e}") from e

    global last_success
    last_success = time.monotonic()
    if response.stop_reason == "refusal":
        raise LLMError("the model declined the request")
    if response.stop_reason == "max_tokens":
        raise LLMError("the answer was cut off (too long)")
    return "".join(block.text for block in response.content if block.type == "text")


def warm_async(on_result=None, **options) -> None:
    """Fetch credentials and open the connection in the background, unless a
    request succeeded recently. Call when a dictation starts so the edit at
    its end is fast. `on_result(error_or_None)` reports the outcome, so the
    app can show that the model is unreachable before the user depends on it."""
    if time.monotonic() - last_success < WARM_SECONDS:
        return

    def _warm() -> None:
        t0 = time.time()
        try:
            complete("Reply with: ok", "ok", max_tokens=8, timeout=15.0, **options)
        except LLMError as e:
            print(f"[ai] warm-up failed: {e}", flush=True)
            if on_result is not None:
                on_result(str(e))
            return
        print(f"[ai] warmed up in {time.time() - t0:.2f}s", flush=True)
        if on_result is not None:
            on_result(None)

    threading.Thread(target=_warm, daemon=True).start()
