"""Browse measured checkpoint comparisons saved on this computer."""

import json
from math import isfinite
from pathlib import Path

from PySide6.QtWidgets import QComboBox, QFileDialog, QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from desktop.training_view import METRICS, TrainingChart
from desktop.widgets import button, card, label
from models.paths import RUNS
from models.sources import digest


class Results(QWidget):
    def __init__(self, play, start_training, preview) -> None:
        super().__init__()
        self.play = play
        self.preview = preview
        self.records: dict[str, dict] = {}
        self.folder = RUNS / "policy-evaluation"
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        controls = QHBoxLayout()
        self.record = QComboBox()
        self.record.setAccessibleName("Confronto salvato")
        self.record.currentIndexChanged.connect(self.show_metrics)
        controls.addWidget(self.record, 1)
        self.play_button = button("Riproduci le due prove", self.play_selected, primary=True)
        controls.addWidget(self.play_button)
        self.preview_button = button("Prova in Simula", self.preview_selected)
        controls.addWidget(self.preview_button)
        controls.addWidget(button("Apri report", self.choose_report))
        layout.addLayout(controls)
        self.status = label("", "muted")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.metrics = QGridLayout()
        self.metrics.setSpacing(12)
        layout.addLayout(self.metrics)
        self.chart = TrainingChart()
        layout.addWidget(self.chart)
        self.train_button = button("Vai ad Addestramento", start_training)
        layout.addWidget(self.train_button)
        layout.addStretch(1)
        self.show_metrics()

    def refresh(self) -> None:
        files = sorted(self.folder.glob("*/result.json"), key=lambda path: path.stat().st_mtime, reverse=True)
        for path in files:
            key = str(path.resolve())
            if key not in self.records:
                self.add_report(path)
            elif not self.records[key]["session"]:
                self.records[key]["session"] = self.load_session(path)
        self.show_metrics()

    def add_report(self, path: Path) -> bool:
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
            if not report["trials"]:
                return False
            if "baseline" not in report and all("pollen" in row for row in report["trials"]):
                report["baseline"] = {"model": "Pollen"}
                for row in report["trials"]:
                    row["baseline"] = row["pollen"]
            if not isinstance(report["baseline"]["model"], str) or not isinstance(report["model"], str):
                return False
            for row in report["trials"]:
                if not isinstance(row["target_mps"], (int, float)) or not isinstance(row["issues"], list):
                    return False
                for key in ("baseline", "candidate"):
                    result = row[key]
                    if not isfinite(result["forward_speed_mps"]):
                        return False
                    if not isinstance(result["alternating_touchdowns"], int):
                        return False
        except (OSError, KeyError, TypeError, ValueError):
            return False
        identity = str(path.resolve())
        report["session"] = self.load_session(path)
        report["has_replay"] = all(self.replayable(row) for row in report["trials"])
        self.records[identity] = report
        self.record.addItem(path.parent.name.replace("-", " "), identity)
        return True

    @staticmethod
    def replayable(row: dict) -> bool:
        poses = row.get("poses")
        if not isinstance(poses, dict):
            return False
        before, after = poses.get("baseline"), poses.get("candidate")
        return isinstance(before, list) and isinstance(after, list) and len(before) == len(after) > 0

    @staticmethod
    def load_session(path: Path) -> list[dict]:
        try:
            pairs = json.loads(path.with_name("session.json").read_text(encoding="utf-8"))["iterations"]
            return [{key: value for key, value in row.items()
                     if key in METRICS and isinstance(value, (int, float)) and isfinite(value)} for row in pairs]
        except (OSError, KeyError, TypeError, ValueError, AttributeError):
            return []

    def choose_report(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(self, "Apri confronto tra checkpoint", str(self.folder),
                                                  "Rapporto di confronto (*.json)")
        if selected:
            self.select_report(Path(selected))

    def select_report(self, path: Path) -> bool:
        identity = str(path.resolve())
        if identity not in self.records and not self.add_report(path):
            self.status.setText("Scegli un rapporto che contenga il confronto fra due checkpoint.")
            return False
        self.record.setCurrentIndex(self.record.findData(identity))
        return True

    def play_selected(self) -> None:
        path = self.record.currentData()
        if path and not self.play(Path(path)):
            self.status.setText("Il rapporto selezionato non è riproducibile.")

    def local_model(self) -> Path | None:
        identity = self.record.currentData()
        if identity:
            report = self.records[identity]
            name = Path(report["model"])
            if name.name == report["model"] and name.suffix.casefold() == ".onnx" and report.get("sha256"):
                return Path(identity).with_name(name.name)
        return None

    def preview_selected(self) -> None:
        path = self.local_model()
        if path is None:
            return
        expected = self.records[self.record.currentData()]["sha256"]
        try:
            if digest(path.read_bytes()) != expected:
                raise ValueError(f"{path.name} è diverso dal modello misurato nel report.")
            if not self.preview(path):
                raise ValueError(f"Impossibile caricare {path.name} nel gemello.")
        except (OSError, ValueError) as exc:
            self.status.setText(str(exc))

    def show_metrics(self) -> None:
        while self.metrics.count():
            panel = self.metrics.takeAt(0).widget()
            panel.hide()
            panel.deleteLater()
        report = self.records.get(self.record.currentData())
        self.chart.set_iterations(report["session"] if report is not None else [])
        self.play_button.setEnabled(report is not None and report["has_replay"])
        model = self.local_model()
        self.preview_button.setVisible(model is not None and model.is_file())
        self.train_button.setVisible(report is None)
        if report is None:
            self.status.setText("Le prove del primo e dell’ultimo checkpoint appariranno qui dopo la valutazione.")
            return
        title = f"{report['baseline']['model']} → {report['model']} · stessa scena, 5 s di prova"
        if not report["has_replay"]:
            title += "\nQuesto rapporto contiene solo le misure."
        selection = report.get("selection")
        if selection and "tested_models" in selection:
            title += f"\nScelto fra {selection['tested_models']} checkpoint e testato su condizioni indipendenti."
        self.status.setText(title)
        for i, row in enumerate(report["trials"]):
            target = row["target_mps"]
            before, after = row["baseline"], row["candidate"]
            errors = [abs(result["forward_speed_mps"] - target) * 1000 for result in (before, after)]
            panel, content = card(f"Comando {target:.2f} m/s")
            content.addWidget(label(f"{before['forward_speed_mps']:.3f} → {after['forward_speed_mps']:.3f} m/s",
                                    "statValue"))
            content.addWidget(label(f"Scarto dal comando  {errors[0]:.1f} → {errors[1]:.1f} mm/s", "muted"))
            content.addWidget(label(f"Appoggi alternati  {before['alternating_touchdowns']} → "
                                    f"{after['alternating_touchdowns']}", "muted"))
            content.addWidget(label("Fuori soglia" if row["issues"] else "Entro le soglie nominali", "metric"))
            self.metrics.addWidget(panel, i // 2, i % 2)
        summary = report.get("robustness", {}).get("summary", [])
        for i, row in enumerate(summary):
            before, after = row.get("baseline", row.get("pollen")), row["candidate"]
            panel, content = card(f"Varianti a {row['target_mps']:.2f} m/s")
            content.addWidget(label(f"{before['passed']} → {after['passed']} su {row['cases']} entro soglia",
                                    "statValue"))
            before_mm = 1000 * before["mean_abs_error_mps"]
            after_mm = 1000 * after["mean_abs_error_mps"]
            content.addWidget(label(f"Scarto medio  {before_mm:.1f} → {after_mm:.1f} mm/s", "muted"))
            self.metrics.addWidget(panel, (len(report["trials"]) + 1) // 2 + i // 2, i % 2)
