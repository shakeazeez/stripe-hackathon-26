"""Deterministic grading and safe explanation fallback for optional assessments."""

from collections.abc import Callable


def normalise_answer(value: str) -> str:
    """Apply deliberately conservative comparison normalisation."""
    return " ".join(value.strip().casefold().split())


def grade_answer(submitted: str, expected: str) -> bool:
    """Grade an objective answer without an LLM or probabilistic behaviour."""
    return normalise_answer(submitted) == normalise_answer(expected)


def explanation_with_fallback(
    explanation_call: Callable[[], str] | None, deterministic_solution: str
) -> str:
    """Use a validated optional explanation or the reviewed solution on any timeout/failure."""
    if explanation_call is None:
        return deterministic_solution
    try:
        candidate = explanation_call().strip()
    except (TimeoutError, RuntimeError):
        return deterministic_solution
    return candidate[:1000] if candidate else deterministic_solution
