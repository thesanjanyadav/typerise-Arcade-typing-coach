"""Pure typing metric calculation helpers."""

from __future__ import annotations

import json
from collections import Counter
from typing import Iterable, Mapping


def calculate_wpm(correct_chars: int, duration_seconds: float) -> float:
    """Compute words per minute: (correct characters / 5) / minutes elapsed."""
    if correct_chars <= 0 or duration_seconds <= 0:
        return 0.0
    minutes = duration_seconds / 60.0
    return round((correct_chars / 5.0) / minutes, 2)


def calculate_accuracy(correct_keystrokes: int, total_keystrokes: int) -> float:
    """Compute percentage accuracy from correct and total keystrokes."""
    if total_keystrokes <= 0:
        return 0.0
    bounded_correct = max(0, min(correct_keystrokes, total_keystrokes))
    return round((bounded_correct / total_keystrokes) * 100.0, 2)


def calculate_longest_streak(outcomes: Iterable[bool]) -> int:
    """Return the longest run of consecutive True outcomes."""
    longest = 0
    current = 0
    for is_correct in outcomes:
        if is_correct:
            current += 1
            if current > longest:
                longest = current
        else:
            current = 0
    return longest


def _normalize_mistake_char(ch: str) -> str:
    """Normalize a mistyped character key for consistent per-letter tracking."""
    if ch == " ":
        return " "
    if ch.isalpha():
        return ch.lower()
    return ch


def evaluate_attempt(
    expected_text: str,
    typed_text: str,
    duration_seconds: float,
    keystrokes: list[Mapping[str, str]] | None = None,
) -> dict:
    """Evaluate WPM, accuracy, longest streak, and per-letter mistakes for an attempt."""
    correct_chars = sum(
        1 for exp, act in zip(expected_text, typed_text) if exp == act
    )

    mistakes: Counter[str] = Counter()
    outcomes: list[bool] = []

    if keystrokes:
        for event in keystrokes:
            expected_ch = event.get("expected", "")
            actual_ch = event.get("actual", "")
            is_correct = bool(expected_ch) and expected_ch == actual_ch
            outcomes.append(is_correct)
            if not is_correct and expected_ch:
                mistakes[_normalize_mistake_char(expected_ch)] += 1
        total_keystrokes = len(keystrokes)
        correct_keystrokes = sum(1 for ok in outcomes if ok)
    else:
        for exp, act in zip(expected_text, typed_text):
            is_correct = exp == act
            outcomes.append(is_correct)
            if not is_correct:
                mistakes[_normalize_mistake_char(exp)] += 1
        total_keystrokes = len(typed_text)
        correct_keystrokes = correct_chars

    wpm = calculate_wpm(correct_chars, duration_seconds)
    accuracy = calculate_accuracy(correct_keystrokes, total_keystrokes)
    longest_streak = calculate_longest_streak(outcomes)

    return {
        "wpm": wpm,
        "accuracy": accuracy,
        "longest_streak": longest_streak,
        "mistakes": dict(mistakes),
        "correct_chars": correct_chars,
        "correct_keystrokes": correct_keystrokes,
        "total_keystrokes": total_keystrokes,
    }


def aggregate_top_mistakes(
    mistakes_json_list: Iterable[str | Mapping[str, int]],
    limit: int = 5,
    letters_only: bool = False,
) -> list[dict]:
    """Aggregate per-letter mistakes across attempts and return top entries."""
    totals: Counter[str] = Counter()
    for raw in mistakes_json_list:
        if isinstance(raw, str):
            try:
                parsed = json.loads(raw or "{}")
            except json.JSONDecodeError:
                continue
        else:
            parsed = raw
        if not isinstance(parsed, Mapping):
            continue
        for char, count in parsed.items():
            if not isinstance(char, str) or not isinstance(count, (int, float)):
                continue
            if count <= 0:
                continue
            if letters_only and not char.isalpha():
                continue
            key = _normalize_mistake_char(char)
            totals[key] += int(count)

    # Prefer alphabetic letters when available, while still surfacing space/punctuation if needed.
    top_items = totals.most_common(limit)
    return [
        {
            "letter": "Space" if ch == " " else ch,
            "raw_char": ch,
            "count": count,
        }
        for ch, count in top_items
    ]
