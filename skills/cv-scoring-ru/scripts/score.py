"""Two screening scenarios for anonymized, manually evaluated criteria. Python 3.9+."""
import json
import sys
from decimal import Decimal, ROUND_HALF_UP


STATES = ("met", "partial", "unmet", "unknown", "binary_unknown")
WEIGHTS = {"must": 2, "nice": 1}


def percentage(units, total):
    value = Decimal(units * 100) / Decimal(total)
    return float(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def categories(must):
    """Possible Talantix buckets if unknowns resolve to any documented state."""
    if not must:
        return []
    partial = must.count("partial")
    if "unmet" in must or partial >= 2:
        return ["Не сейчас"]
    possible = ["Можно рассмотреть"] if partial else ["Подходит"]
    if "unknown" in must or "binary_unknown" in must:
        if not partial and "unknown" in must:
            possible.append("Можно рассмотреть")
        possible.append("Не сейчас")
    return possible


def score(data):
    if not isinstance(data, dict) or set(data) != set(WEIGHTS):
        raise ValueError("Нужны только поля must и nice.")
    earned = possible = total = 0
    counts = {}
    for key, weight in WEIGHTS.items():
        states = data[key]
        if not isinstance(states, list) or not all(s in STATES for s in states):
            raise ValueError(f"{key} должен быть списком met, partial, unmet, unknown или binary_unknown.")
        counts[key] = {state: states.count(state) for state in STATES}
        # Count half-points as integers. Unknowns define bounds, not a penalty.
        earned += weight * (2 * counts[key]["met"] + counts[key]["partial"])
        possible += 2 * weight * (counts[key]["unknown"] + counts[key]["binary_unknown"])
        total += 2 * weight * len(states)
    if not total:
        raise ValueError("Без критериев оценка невозможна.")
    return {
        "counts": counts,
        "workable_scenario": {
            "points_min": earned / 2,
            "points_max": (earned + possible) / 2,
            "out_of": total / 2,
            "percent_min": percentage(earned, total),
            "percent_max": percentage(earned + possible, total),
        },
        "talantix_possible": categories(data["must"]),
    }


def unique_keys(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Повторяющийся ключ.")
    return dict(pairs)


def main():
    if len(sys.argv) != 1:
        sys.exit("Передайте один JSON через стандартный ввод без аргументов.")
    try:
        data = json.load(sys.stdin, object_pairs_hook=unique_keys)
        print(json.dumps(score(data), ensure_ascii=False, indent=2))
    except (ValueError, RecursionError):
        sys.exit('Ожидается JSON с массивами must и nice. Допустимы met, partial, '
                 'unmet, unknown и binary_unknown. Нужен хотя бы один критерий. Не передавайте текст резюме.')


if __name__ == "__main__":
    main()
