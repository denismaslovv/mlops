import json
import sys
from pathlib import Path

DAGS = Path(__file__).resolve().parents[1] / "airflow" / "dags"
sys.path.insert(0, str(DAGS))

from chem_etl_lib import extract, load, transform  # noqa: E402


def test_clean_csv(tmp_path):
    source = DAGS.parent / "input" / "substances.csv"
    result = transform(extract(source))
    assert result["summary"] == {
        "input_rows": 6, "clean_rows": 4, "invalid_rows": 1,
        "duplicates": 1, "total_amount_mol": 2.75,
    }
    assert load(result, tmp_path) == result["summary"]
    assert json.loads((tmp_path / "summary.json").read_text()) == result["summary"]
    assert len(extract(tmp_path / "clean.csv")) == 4


def test_invalid_and_empty_rows():
    result = transform([
        {}, {"formula": "A", "molar_mass_g_mol": "nan", "mass_g": "1"},
        {"formula": "B", "molar_mass_g_mol": "1", "mass_g": "-2"},
    ])
    assert result["summary"]["invalid_rows"] == 3
    assert not result["rows"]
    assert transform([])["summary"]["total_amount_mol"] == 0
