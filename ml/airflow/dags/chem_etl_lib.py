"""CSV cleaning and amount-of-substance calculations."""
import csv
import json
import math
from pathlib import Path


def extract(path):
    with Path(path).open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def transform(rows):
    clean = []
    seen = set()
    invalid = duplicates = 0
    for row in rows:
        try:
            formula = row["formula"].strip()
            molar = float(row["molar_mass_g_mol"])
            mass = float(row["mass_g"])
            if not formula or not math.isfinite(molar) or not math.isfinite(mass):
                raise ValueError("invalid value")
            if molar <= 0 or mass < 0:
                raise ValueError("invalid mass")
        except (KeyError, TypeError, ValueError, AttributeError):
            invalid += 1
            continue
        key = formula, molar, mass
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        clean.append({
            "formula": formula, "molar_mass_g_mol": molar, "mass_g": mass,
            "amount_mol": round(mass / molar, 6),
        })
    summary = {
        "input_rows": len(rows), "clean_rows": len(clean),
        "invalid_rows": invalid, "duplicates": duplicates,
        "total_amount_mol": round(sum(row["amount_mol"] for row in clean), 6),
    }
    return {"rows": clean, "summary": summary}


def load(result, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    with (output / "clean.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=[
            "formula", "molar_mass_g_mol", "mass_g", "amount_mol",
        ])
        writer.writeheader()
        writer.writerows(result["rows"])
    (output / "summary.json").write_text(
        json.dumps(result["summary"], indent=2) + "\n", encoding="utf-8"
    )
    return result["summary"]
