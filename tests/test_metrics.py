"""Unit tests for WPM, accuracy, longest streak, and mistake aggregation."""

from app.services.metrics import (
    aggregate_top_mistakes,
    calculate_accuracy,
    calculate_longest_streak,
    calculate_wpm,
    evaluate_attempt,
)


def test_calculate_wpm():
    # 250 correct characters in 60 seconds = 50 words / 1 min = 50 WPM
    assert calculate_wpm(250, 60.0) == 50.0
    # 150 correct characters in 30 seconds = 30 words / 0.5 min = 60 WPM
    assert calculate_wpm(150, 30.0) == 60.0
    assert calculate_wpm(0, 30.0) == 0.0
    assert calculate_wpm(100, 0.0) == 0.0


def test_calculate_accuracy():
    assert calculate_accuracy(100, 100) == 100.0
    assert calculate_accuracy(45, 50) == 90.0
    assert calculate_accuracy(0, 0) == 0.0
    assert calculate_accuracy(120, 100) == 100.0


def test_calculate_longest_streak():
    assert calculate_longest_streak([True, True, False, True, True, True, False, True]) == 3
    assert calculate_longest_streak([False, False]) == 0
    assert calculate_longest_streak([]) == 0
    assert calculate_longest_streak([True, True, True, True]) == 4


def test_evaluate_attempt_with_keystrokes():
    expected = "hello world"
    keystrokes = [
        {"expected": "h", "actual": "h"},
        {"expected": "e", "actual": "a"},  # mistake on 'e'
        {"expected": "l", "actual": "l"},
        {"expected": "l", "actual": "l"},
        {"expected": "o", "actual": "o"},
    ]
    res = evaluate_attempt(
        expected_text=expected,
        typed_text="hallo",
        duration_seconds=12.0,
        keystrokes=keystrokes,
    )
    assert res["accuracy"] == 80.0
    assert res["longest_streak"] == 3
    assert res["mistakes"] == {"e": 1}
    # 4 correct chars out of "hallo" vs "hello" -> (4/5)/0.2 = 4.0 WPM
    assert res["wpm"] == 4.0


def test_aggregate_top_mistakes():
    samples = [
        '{"a": 3, "t": 1, "E": 2}',
        '{"e": 4, "a": 1, "z": 5, "s": 2, "q": 1, "x": 1}',
    ]
    top = aggregate_top_mistakes(samples, limit=5)
    assert len(top) == 5
    assert top[0] == {"letter": "e", "raw_char": "e", "count": 6}
    assert top[1] == {"letter": "z", "raw_char": "z", "count": 5}
    assert top[2] == {"letter": "a", "raw_char": "a", "count": 4}
