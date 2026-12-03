"""Route subsequent launches to the Studio already open for this user profile."""

from hashlib import sha256
import json
import os
from time import monotonic, sleep

from PySide6.QtCore import QLockFile, QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket


MAX_REQUEST = 16_384


class Instance(QObject):
    activated = Signal(dict)

    def __init__(self, profile, parent) -> None:
        super().__init__(parent)
        key = sha256(os.path.normcase(str(profile)).encode("utf-8")).hexdigest()[:32]
        self.name = f"microduck-studio-{key}"
        lock_path = profile / "runs" / "startup" / "studio.lock"
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = QLockFile(str(lock_path))
        self.lock.setStaleLockTime(0)
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.server.newConnection.connect(self.accept)

    def claim(self) -> bool:
        if not self.lock.tryLock(0):
            if self.lock.error() == QLockFile.LockError.LockFailedError:
                return False
            raise OSError("Impossibile scrivere nella cartella dati di Microduck Studio.")
        QLocalServer.removeServer(self.name)
        if not self.server.listen(self.name):
            self.close()
            raise OSError(f"Impossibile avviare il canale di apertura: {self.server.errorString()}")
        return True

    def accept(self) -> None:
        while self.server.hasPendingConnections():
            socket = self.server.nextPendingConnection()
            socket.setReadBufferSize(MAX_REQUEST + 1)
            socket.disconnected.connect(socket.deleteLater)
            socket.readyRead.connect(lambda s=socket: self.read(s))
            self.read(socket)

    def read(self, socket) -> None:
        if socket.bytesAvailable() > MAX_REQUEST:
            socket.abort()
            return
        if not socket.canReadLine():
            return
        try:
            request = json.loads(bytes(socket.readLine()))
        except (ValueError, UnicodeError):
            socket.abort()
            return
        if not isinstance(request, dict):
            socket.abort()
            return
        self.activated.emit(request)
        socket.write(b"ok\n")
        socket.disconnectFromServer()

    def forward(self, request: dict) -> None:
        message = json.dumps(request).encode("utf-8") + b"\n"
        if len(message) > MAX_REQUEST:
            raise ValueError("Il percorso del rapporto è troppo lungo.")
        socket = QLocalSocket(self)
        deadline = monotonic() + 2.5
        while True:
            socket.connectToServer(self.name)
            if socket.waitForConnected(250):
                break
            socket.abort()
            if monotonic() >= deadline:
                raise OSError("Studio è già aperto. Attendi che finisca l’avvio e riprova.")
            sleep(0.05)
        socket.write(message)
        if socket.bytesToWrite() and not socket.waitForBytesWritten(1000):
            raise OSError("Studio è già aperto. Riprova quando la finestra risponde.")
        if not socket.canReadLine():
            socket.waitForReadyRead(45_000)
        if bytes(socket.readLine()) != b"ok\n":
            raise OSError("Studio è già aperto. Riprova quando la finestra risponde.")

    def close(self) -> None:
        if self.lock.isLocked():
            self.server.close()
            self.lock.unlock()
