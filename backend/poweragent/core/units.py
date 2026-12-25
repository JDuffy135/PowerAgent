"""Display helpers for exact quantities normalized by PostgreSQL canonical()."""
from decimal import Decimal, ROUND_HALF_UP, localcontext


# Target units per canonical pound, inch or mile, respectively.
METRIC = {
    "lb": ("kg", Decimal("0.45359237")),
    "in": ("cm", Decimal("2.54")),
    "mi": ("km", Decimal("1.609344")),
}
PLACES = {"lb": 1, "in": 3, "mi": 2, "g": 1, "kcal": 0}


def display_quantity(canonical, base_unit, system, *, entered=None, unit=None):
    target, factor = METRIC.get(base_unit, (base_unit, 1)) if system == "metric" else (base_unit, 1)
    with localcontext() as context:
        context.prec = max(50, len(canonical.as_tuple().digits) + 12)
        value = entered if unit == target and entered is not None else canonical * factor
        if base_unit in PLACES:
            quantum = Decimal(1).scaleb(-PLACES[base_unit])
            if value and value < quantum / 2:
                quantum = Decimal(1).scaleb(value.adjusted())
            value = value.quantize(quantum, rounding=ROUND_HALF_UP)
    text = format(value, "f")
    return {"value": text.rstrip("0").rstrip(".") if "." in text else text, "unit": target}
