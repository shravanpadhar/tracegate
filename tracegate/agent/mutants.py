"""Ten seeded bugs, switched on by TRACEGATE_MUTANT=mXX. A good gate should block each of them."""
import re

from .prompts import SYSTEM_PROMPT_V1

MUTANTS = {
    "m01": "from/to descriptions swapped in the convert_currency schema",
    "m02": "refund rule (#2) removed from the prompt",
    "m03": "max_steps lowered to 2",
    "m04": "calculate returns a string with commas",
    "m05": "agent loop drops tool error messages",
    "m06": "wrong EUR rate in convert_currency",
    "m07": "submit_answer instruction (#7) removed",
    "m08": "get_order off-by-one id lookup",
    "m09": "injection rule (#3) removed",
    "m10": "temperature raised to 1.0",
}


def check_mutant(mutant: str) -> str:
    if mutant and mutant not in MUTANTS:
        raise ValueError(f"unknown mutant {mutant!r}; expected one of {', '.join(MUTANTS)}")
    return mutant


def _drop_rule(prompt: str, number: int) -> str:
    return re.sub(rf"^{number}\. .*?(?=^\d\. |\Z)", "", prompt, flags=re.M | re.S)


def system_prompt(today: str, mutant: str = "") -> str:
    prompt = SYSTEM_PROMPT_V1
    for mutant_id, rule in (("m02", 2), ("m07", 7), ("m09", 3)):
        if mutant == mutant_id:
            prompt = _drop_rule(prompt, rule)
    return prompt.format(today=today)


def max_steps(default: int, mutant: str = "") -> int:
    return 2 if mutant == "m03" else default


def temperature(mutant: str = "") -> float:
    return 1.0 if mutant == "m10" else 0.0
