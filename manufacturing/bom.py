"""Read and audit the local retail cost snapshot without floating-point rounding."""

import argparse
import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import re
from urllib.parse import urlparse

from models.sources import ROOT


SOURCE = ROOT / "manufacturing" / "bom-costs.csv"
SCOPES = {"prototipo", "banco"}


@dataclass(frozen=True)
class Part:
    code: str
    category: str
    component: str
    quantity: int | None
    unit_eur: Decimal | None
    supplier: str
    source_url: str
    checked: str
    tax: str
    scope: str
    evidence: str
    note: str

    @property
    def line_eur(self) -> Decimal | None:
        return self.unit_eur * self.quantity if self.unit_eur is not None else None


def load(path: Path = SOURCE) -> list[Part]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    result, known_codes = [], set()
    for row in rows:
        code = row["code"]
        if code in known_codes or not code or row["scope"] not in SCOPES or not row["evidence"] or not row["note"]:
            raise ValueError(f"Riga distinta incompleta o duplicata: {code}")
        quantity = int(row["quantity"]) if row["quantity"] else None
        if quantity is not None and quantity <= 0:
            raise ValueError(f"Quantità non positiva: {code}")
        amount = row["unit_eur"]
        url = urlparse(row["source_url"])
        if amount:
            if (not re.fullmatch(r"\d+\.\d{2}", amount) or Decimal(amount) <= 0 or quantity is None
                    or not row["supplier"] or url.scheme != "https" or not url.netloc or not row["tax"]):
                raise ValueError(f"Preventivo retail incompleto: {code}")
            date.fromisoformat(row["checked"])
        if row["source_url"] and (url.scheme != "https" or not url.netloc):
            raise ValueError(f"Collegamento non HTTPS: {code}")
        result.append(Part(code, row["category"], row["component"], quantity, Decimal(amount) if amount else None,
                           row["supplier"], row["source_url"], row["checked"], row["tax"], row["scope"],
                           row["evidence"], row["note"]))
        known_codes.add(code)
    if not result:
        raise ValueError("Distinta vuota.")
    return result


def estimate(parts: list[Part], scope: str) -> dict:
    included = [part for part in parts if part.scope == scope]
    quoted = [part for part in included if part.line_eur is not None]
    return {
        "subtotal_eur": str(sum((part.line_eur for part in quoted), Decimal("0.00"))),
        "priced_lines": len(quoted),
        "open_lines": [part.code for part in included if part.line_eur is None],
    }


def money(value: Decimal | str | None) -> str:
    if value is None:
        return "Da quotare"
    text = f"{Decimal(value):,.2f}"
    return text.translate(str.maketrans(",.", ".,")) + " €"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/reference/bom-costs.json"))
    args = parser.parse_args()
    parts = load()
    report = {scope: estimate(parts, scope) for scope in sorted(SCOPES)}
    report["line_totals_eur"] = {part.code: str(part.line_eur) for part in parts if part.line_eur is not None}
    report["price_dates"] = sorted({part.checked for part in parts if part.unit_eur is not None})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for scope in sorted(SCOPES):
        summary = report[scope]
        print(f"{scope}: {money(summary['subtotal_eur'])}, {summary['priced_lines']} quotazioni, "
              f"{len(summary['open_lines'])} voci aperte")


if __name__ == "__main__":
    main()
