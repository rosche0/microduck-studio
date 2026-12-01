from decimal import Decimal
from pathlib import Path

import pytest

from manufacturing.bom import SOURCE, estimate, load, money


def test_costs_include_15_servos_and_keep_unpriced_and_bench_rows_outside_subtotal():
    parts = load()
    servo = next(item for item in parts if item.code == "ACT")
    assert servo.quantity == 15 and servo.line_eur == Decimal("629.25")
    assert estimate(parts, "prototipo") == {
        "subtotal_eur": "916.93", "priced_lines": 13,
        "open_lines": ["PCB", "BRIDGE", "POWER", "WIRE", "FAST", "PRINT"],
    }
    assert estimate(parts, "banco")["subtotal_eur"] == "55.95"
    assert money(None) == "Da quotare"
    assert money(servo.line_eur) == "629,25 €"


def test_missing_price_source_cannot_pass_as_verified_quote(tmp_path: Path):
    malformed = SOURCE.read_text(encoding="utf-8").replace("https://www.mybotshop.de/DYNAMIXEL-XL330-M288-T_1", "")
    target = tmp_path / "distinta.csv"
    target.write_text(malformed, encoding="utf-8")
    with pytest.raises(ValueError, match="ACT"):
        load(target)
