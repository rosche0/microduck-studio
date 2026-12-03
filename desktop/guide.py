"""Offline quick-start and links to the Studio workflows."""

from PySide6.QtWidgets import QHBoxLayout, QTextBrowser, QVBoxLayout, QWidget

from desktop.widgets import button
from desktop.workspace import open_path
from models.paths import PROFILE, ROOT, RUNS


class Guide(QWidget):
    def __init__(self, navigate, show_message) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        actions = QHBoxLayout()
        actions.addWidget(button("Apri Simula", lambda: navigate("Gemello digitale"), primary=True))
        actions.addWidget(button("Apri Assistente", lambda: navigate("Assistente")))
        actions.addWidget(button("Apri Addestra", lambda: navigate("Addestramento")))
        actions.addStretch()
        self.manual = button("Manuale tecnico", self.show_manual)
        self.manual.setCheckable(True)
        actions.addWidget(self.manual)
        actions.addWidget(button("Apri dati e registro", lambda: self.open_data(show_message)))
        layout.addLayout(actions)
        self.document = QTextBrowser()
        self.document.setObjectName("quickGuide")
        self.document.setOpenLinks(False)
        layout.addWidget(self.document, 1)
        self.show_manual(False)

    def show_manual(self, detailed: bool) -> None:
        name = "robotics-studio.md" if detailed else "primi-passi.md"
        self.document.setMarkdown((ROOT / "documentation" / name).read_text(encoding="utf-8"))
        title = "Manuale tecnico" if detailed else "Guida rapida"
        self.document.setAccessibleName(f"{title} di Microduck Studio")
        self.manual.setText("Torna alla guida rapida" if detailed else "Manuale tecnico")

    def open_data(self, show_message) -> None:
        try:
            (RUNS / "startup").mkdir(parents=True, exist_ok=True)
            if open_path(PROFILE):
                return
        except OSError as exc:
            show_message(exc)
            return
        show_message(f"Apri questa cartella in Esplora file: {PROFILE}")
