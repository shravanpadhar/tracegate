import pytest

from tracegate.agent.safe_calc import CalcError, safe_calc


@pytest.mark.parametrize("expression,value", [
    ("1+2*3", 7), ("(899 + 1299) * 2", 4396), ("10/4", 2.5), ("round(10/3, 2)", 3.33), ("-5 + 8", 3)])
def test_arithmetic(expression, value):
    assert safe_calc(expression) == value


@pytest.mark.parametrize("expression", [
    "__import__('os')", "open('x')", "9**9**9", "a+1", "[1,2]", "1,000*2", "1/0", "", "1+" * 200])
def test_rejects_everything_else(expression):
    with pytest.raises(CalcError):
        safe_calc(expression)
