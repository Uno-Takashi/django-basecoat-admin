"""The expressions of `conditional_fields`."""

import pytest

from basecoat_admin.domain.conditions import condition_fields, parse_condition
from basecoat_admin.domain.errors import ConditionError

STATUS = ["field", "status"]


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("express", ["field", "express"]),
        ("!express", ["!", ["field", "express"]]),
        ("status == 'sent'", ["==", STATUS, ["value", "sent"]]),
        ('status === "it\'s"', ["==", STATUS, ["value", "it's"]]),
        (r"status !== 'it\'s'", ["!=", STATUS, ["value", "it's"]]),
        ("total >= 10.5", [">=", ["field", "total"], ["value", 10.5]]),
        ("total<-3", ["<", ["field", "total"], ["value", -3]]),
        ("vip == true", ["==", ["field", "vip"], ["value", True]]),
        ("due != null", ["!=", ["field", "due"], ["value", None]]),
        ("a || b && c", ["||", ["field", "a"], ["&&", ["field", "b"], ["field", "c"]]]),
        ("(a || b) && c", ["&&", ["||", ["field", "a"], ["field", "b"]], ["field", "c"]]),
        ("!(a == 1)", ["!", ["==", ["field", "a"], ["value", 1]]]),
        ("名前 == '花'", ["==", ["field", "名前"], ["value", "花"]]),
        ("  a  ", ["field", "a"]),
    ],
)
def test_parse(expression, expected):
    assert parse_condition(expression) == expected


@pytest.mark.parametrize(
    ("expression", "reason"),
    [
        ("", "ends too early"),
        ("status ==", "ends too early"),
        ("(a", "a '\\)' is missing"),
        ("a b", "unexpected 'b'"),
        ("a = 1", "unexpected '='"),
        ("a == 'x", 'unexpected "\'"'),
        ("a == )", "unexpected '\\)'"),
        ("-a", "unexpected 'a'"),
        ("a.b", "unexpected '.'"),
        ("alert(1)", "unexpected '\\('"),
        ("a == b == c", "unexpected '=='"),
    ],
)
def test_mistakes(expression, reason):
    with pytest.raises(ConditionError, match=reason):
        parse_condition(expression)


def test_fields():
    assert list(condition_fields(parse_condition("a && (b == 1 || !c)"))) == ["a", "b", "c"]
