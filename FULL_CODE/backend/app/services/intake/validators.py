"""Unit normalisation and plausibility checks for extracted values.

Plausibility here only decides whether a value is shown as plausible or "check this value";
it never changes or hides a reading and is not a clinical rule. The existing safety engine
(ml/h1_rules.py) remains the only place that interprets measurements clinically.
"""
from datetime import date, datetime

PLAUSIBLE = {
    "systolic": (50, 260, "mmHg"),
    "diastolic": (20, 160, "mmHg"),
    "heart_rate": (25, 250, "beats/min"),
    "respiratory_rate": (4, 70, "breaths/min"),
    "temperature": (30, 45, "°C"),
    "spo2": (50, 100, "%"),
    "age": (0, 125, "years"),
    "severity": (0, 10, ""),
    "duration_hours": (0, 87600, "hours"),
}


def plausible(field: str, value: float) -> bool:
    low, high, _ = PLAUSIBLE[field]
    return low <= value <= high


def temperature_celsius(value: float, unit: str | None) -> tuple[float, str | None]:
    """Return (°C, note). Fahrenheit is converted only when stated or unambiguous (86–113)."""
    unit = (unit or "").strip().lower().replace("°", "").replace("degrees", "").strip()
    if unit.startswith("f") or (not unit.startswith("c") and 86 <= value <= 113):
        return round((value - 32) * 5 / 9, 1), f"Converted from {value:g} °F"
    return value, None


MONTHS = {name: index for index, names in enumerate((
    ("jan", "january"), ("feb", "february"), ("mar", "march"), ("apr", "april"), ("may",), ("jun", "june"),
    ("jul", "july"), ("aug", "august"), ("sep", "sept", "september"), ("oct", "october"), ("nov", "november"),
    ("dec", "december")), start=1) for name in names}


def parse_date(text: str) -> date | None:
    """Parse DD/MM/YYYY, DD-MM-YY, DD Mon YYYY (Indian day-first convention)."""
    text = text.strip().replace(".", "/")
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    parts = text.replace(",", " ").split()
    if len(parts) == 3 and parts[0].isdigit() and parts[2].isdigit() and parts[1].lower() in MONTHS:
        try:
            return date(int(parts[2]), MONTHS[parts[1].lower()], int(parts[0]))
        except ValueError:
            return None
    return None
