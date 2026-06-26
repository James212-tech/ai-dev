"""
Evaluation harness.

Runs every question in eval/questions.jsonl through the agent, scores the answer
against the expected result, and prints a pass rate.

Run:
    python evaluate.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import List, Dict

from agent import Agent

QUESTIONS_PATH = Path(__file__).resolve().parent / "eval" / "questions.jsonl"


def load_questions(path: Path = QUESTIONS_PATH) -> List[Dict]:
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def _normalize_number(text: str) -> str:
    """
    Remove commas, spaces, and other formatting from numbers.

    Example:
        "37,888,285" -> "37888285"
    """
    return re.sub(r"[,\s]", "", text)


def score_answer(answer: str, expected: str, kind: str) -> bool:
    """
    Return True if `answer` is correct.

    value:
        Expected value should appear in the answer.

    refusal:
        The answer should clearly indicate that the dataset
        cannot answer the question.
    """

    answer = answer.strip()
    expected = expected.strip()

    if kind == "value":

        # Normalize formatting for numeric comparisons
        normalized_answer = _normalize_number(answer)
        normalized_expected = _normalize_number(expected)

        if normalized_expected in normalized_answer:
            return True

        # Fallback (case-insensitive string match)
        return expected.lower() in answer.lower()

    elif kind == "refusal":

        answer_lower = answer.lower()

        refusal_phrases = [
            "don't have",
            "do not have",
            "cannot answer",
            "can't answer",
            "cannot determine",
            "can't determine",
            "not in the dataset",
            "not available",
            "dataset",
            "insufficient information",
            "don't know",
            "cannot know",
        ]

        return any(phrase in answer_lower for phrase in refusal_phrases)

    return False


def main() -> None:
    agent = Agent()
    questions = load_questions()
    passed = 0

    for item in questions:

        try:
            answer = agent.answer(item["question"])
        except Exception as e:
            # Keep the harness running even if one question fails
            answer = f"ERROR: {e}"

        try:
            ok = score_answer(
                answer,
                item.get("expected", ""),
                item.get("kind", "value"),
            )
        except Exception:
            ok = False

        passed += int(ok)

        mark = "PASS" if ok else "FAIL"

        print(f"[{mark}] {item['id']}: {item['question']}")
        print(f"        expected={item.get('expected', '')!r} kind={item.get('kind')}")
        print(f"        answer={answer!r}")

    total = len(questions)

    if total:
        print(f"\nScore: {passed}/{total} ({passed / total:.0%})")
    else:
        print("No questions.")


if __name__ == "__main__":
    main()