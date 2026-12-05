"""Compare two query results."""


def same_result(got: list, gold: list) -> bool:
    """Same rows in any order; column order ignored; small rounding differences allowed."""
    def normalise(rows):
        return sorted((sorted(row, key=str) for row in rows), key=str)

    got, gold = normalise(got), normalise(gold)
    if [len(r) for r in got] != [len(r) for r in gold]:
        return False
    for a, b in zip((v for r in got for v in r), (v for r in gold for v in r)):
        if isinstance(a, str) or isinstance(b, str) or a is None or b is None:
            if a != b:
                return False
        elif abs(float(a) - float(b)) > 0.051:
            return False
    return True


# usage: evaluate.py [dev|test] [baseline|fewshot|retry|full]
