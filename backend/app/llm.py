"""Thin Anthropic wrapper with structured outputs.

Provider is abstracted behind ``structured()`` so swapping to another LLM is a
one-function change. When ``USE_LLM`` is false (no key, or explicitly disabled)
callers fall back to deterministic logic in enrich.py / synthesize.py, so the
whole pipeline still runs offline.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Optional, Type, TypeVar

from pydantic import BaseModel

from app import config

log = logging.getLogger("nixo.llm")

T = TypeVar("T", bound=BaseModel)


@lru_cache(maxsize=1)
def get_client():
    import anthropic

    return anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)


def structured(
    *,
    model: str,
    system: str,
    user: str,
    schema: Type[T],
    max_tokens: int = 700,
) -> Optional[T]:
    """Return a parsed ``schema`` instance, or None if the LLM is unavailable/fails.

    Uses Anthropic's structured outputs (``messages.parse`` + Pydantic) so the
    response is guaranteed to validate against ``schema``.
    """
    if not config.USE_LLM:
        return None
    try:
        resp = get_client().messages.parse(
            model=model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_format=schema,
        )
        return resp.parsed_output
    except Exception as exc:  # network, auth, schema, refusal — degrade gracefully
        log.warning("LLM call failed (%s); falling back to deterministic path", exc)
        return None
