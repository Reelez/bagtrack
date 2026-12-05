"""SMTP boundary: the real `send_email` against a local fake SMTP server."""

import socket
import socketserver
import threading
from collections.abc import Iterator

import pytest

from app.core.config import Settings
from app.services import mailer
from app.services.mailer import send_email  # bound before the autouse patch


class _SmtpHandler(socketserver.StreamRequestHandler):
    """Minimal SMTP dialogue: EHLO, MAIL, RCPT, DATA, QUIT."""

    def _reply(self, line: str) -> None:
        self.wfile.write(f"{line}\r\n".encode())

    def handle(self) -> None:
        self._reply("220 fake ESMTP")
        in_data = False
        data: list[str] = []
        for raw in self.rfile:
            line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
            if in_data:
                if line == ".":
                    in_data = False
                    self.server.messages.append("\n".join(data))  # type: ignore[attr-defined]
                    data = []
                    self._reply("250 queued")
                else:
                    data.append(line)
                continue
            command = line.upper()
            if command.startswith(("EHLO", "HELO")):
                self._reply("250 fake")
            elif command.startswith(("MAIL", "RCPT")):
                self._reply("250 ok")
            elif command == "DATA":
                in_data = True
                self._reply("354 end with .")
            elif command == "QUIT":
                self._reply("221 bye")
                return
            else:
                self._reply("250 ok")


class _Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _SmtpHandler)
        self.messages: list[str] = []


@pytest.fixture
def smtp_server() -> Iterator[_Server]:
    server = _Server()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


def _use_settings(monkeypatch: pytest.MonkeyPatch, port: int) -> None:
    settings = Settings(
        smtp_host="127.0.0.1", smtp_port=port, smtp_from="bt@test.local"
    )
    monkeypatch.setattr(mailer, "get_settings", lambda: settings)


def test_send_email_delivers_message_to_smtp_server(
    monkeypatch: pytest.MonkeyPatch, smtp_server: _Server
) -> None:
    _use_settings(monkeypatch, smtp_server.server_address[1])
    send_email("ana@example.com", "Subject line", "Body text")
    assert len(smtp_server.messages) == 1
    message = smtp_server.messages[0]
    assert "To: ana@example.com" in message
    assert "From: bt@test.local" in message
    assert "Subject: Subject line" in message
    assert "Body text" in message


def test_send_email_raises_when_server_is_unreachable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        free_port = probe.getsockname()[1]
    _use_settings(monkeypatch, free_port)  # nothing listens on this port
    with pytest.raises(OSError):
        send_email("ana@example.com", "Subject", "Body")
