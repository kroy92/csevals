"""Exact match and Text match, like the built-in evaluation's methods. Plain code, no judge.

Both compare the chatbot's last answer with the case's expected_answer. Exact match needs the very same text.
Text match scores how alike the wording is, from 0 to 100: the cosine similarity of the two texts' word
counts (class 12 vectors: each text is a vector of word counts, and the score is the cosine of the angle
between the two). As in the built-in methods, a case without an expected answer is invalid.
"""

import math
import re

from csevals.checks_text import with_line_breaks
from csevals.validate_cases import text_in

NO_EXPECTED_ANSWER = "Expected an expected_answer to compare with. Found none, so this could not be checked."


def answer_checks(case, trace):
    """Exact match (expect_exact = yes) and Text match (text_match_min) of the last answer, as grades."""
    grades = []
    expected = text_in(case, "expected_answer")
    answer = answer_of(trace)
    if text_in(case, "expect_exact") == "yes":
        result, reason = exact_match(expected, answer)
        grades.append({"check": "expect_exact", "result": result, "reason": reason})
    if text_in(case, "text_match_min") != "":
        result, reason = text_match(expected, answer, int(text_in(case, "text_match_min")))
        grades.append({"check": "text_match_min", "result": result, "reason": reason})
    return grades


def answer_of(trace):
    """The chatbot's last answer: its messages' text in the last turn that has any (after the greeting)."""
    answer = ""
    for turn in trace["turns"][1:]:
        texts = []
        for message in turn["messages"]:
            text = with_line_breaks(message["text"]).strip()
            if text != "":
                texts.append(text)
        if len(texts) > 0:
            answer = "\n".join(texts)
    return answer


def exact_match(expected, answer):
    """Pass only when the answer is the expected answer, character for character."""
    if expected == "":
        return "invalid", NO_EXPECTED_ANSWER
    if answer == expected:
        return "pass", "Expected exactly '" + expected + "'. Found the same."
    return "fail", "Expected exactly '" + expected + "'. Found '" + shortened(answer) + "'."


def text_match(expected, answer, minimum):
    """Pass when the wording is at least minimum out of 100 like the expected answer."""
    if expected == "":
        return "invalid", NO_EXPECTED_ANSWER
    score = round(cosine_similarity(expected, answer) * 100)
    reason = "Expected wording at least " + str(minimum) + " out of 100 like the expected answer. "
    reason = reason + "Found " + str(score) + "."
    if score >= minimum:
        return "pass", reason
    return "fail", reason


def word_counts(text):
    """How many times each word is in the text, in small letters, like {"leave": 2, "days": 1}."""
    counts = {}
    for word in re.findall(r"\w+", text.lower()):
        counts[word] = counts.get(word, 0) + 1
    return counts


def cosine_similarity(text_a, text_b):
    """How alike two texts' wording is: 0 (no word in common) to 1 (the same words, equally often)."""
    counts_a = word_counts(text_a)
    counts_b = word_counts(text_b)
    # cos(angle) = (a . b) / (|a| |b|), and |a| |b| is the square root of (|a| squared times |b| squared).
    # One square root at the end keeps the sums exact, so two texts with the same words score exactly 1.
    dot = 0
    for word in counts_a:
        dot = dot + counts_a[word] * counts_b.get(word, 0)
    squared_a = squared_length(counts_a)
    squared_b = squared_length(counts_b)
    if squared_a == 0 or squared_b == 0:
        return 0.0
    return dot / math.sqrt(squared_a * squared_b)


def squared_length(counts):
    """The squared length of a vector of word counts: the sum of the squared counts."""
    total = 0
    for word in counts:
        total = total + counts[word] * counts[word]
    return total


def shortened(text):
    """At most 200 characters of a text, so a long answer does not fill the report."""
    if len(text) > 200:
        return text[:200] + "..."
    return text
