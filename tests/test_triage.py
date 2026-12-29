import pytest

from resolveai.priority import priority
from resolveai.tone import heuristic


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("My account was hacked and I already called", "critical"),
        ("Both card charges posted, please review this order", "high"),
        ("I already reported the shipping error", "high"),
        ("Neither of the two charges posted", "medium"),
        ("What is the order status?", "medium"),
        ("I hate this service, I am furious", "low"),
        ("What are your hours?", "low"),
    ],
)
def test_precedence(query, expected):
    label, reasons = priority(query)
    assert label == expected and reasons[0].startswith("Rule")


def test_tone_and_ambiguity():
    assert heuristic("Not happy with delivery")[0] == "negative"
    assert heuristic("Thank you but I am disappointed")[0] == "unknown"
    assert heuristic("Excellent service")[0] == "positive"
    assert heuristic("Can I call?")[0] == "neutral"
