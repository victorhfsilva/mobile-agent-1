"""Fixtures compartilhadas: servidor LLM falso e alvo HTTP local."""

from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


# ----------------------------------------------------------------------
class _QuietHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: D102
        return

    def _body(self) -> bytes:
        length = int(self.headers.get("content-length") or 0)
        return self.rfile.read(length) if length else b""

    def _send(self, status: int, payload: Any, content_type: str = "application/json") -> None:
        if isinstance(payload, (dict, list)):
            data = json.dumps(payload).encode()
        elif isinstance(payload, str):
            data = payload.encode()
        else:
            data = payload or b""
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if data:
            self.wfile.write(data)


class MockLLM:
    """Servidor compatível com OpenAI que devolve respostas roteirizadas."""

    def __init__(self) -> None:
        self.script: list[Any] = []
        self.requests: list[dict[str, Any]] = []
        self.models = ["mock-model", "mock-model-mini"]
        self.fail_first: int | None = None
        self.base_url = ""
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    # ------------------------------------------------------------------
    def start(self) -> str:
        outer = self

        class Handler(_QuietHandler):
            def do_GET(self) -> None:  # noqa: N802
                if self.path.endswith("/models"):
                    self._send(200, {"object": "list", "data": [{"id": m} for m in outer.models]})
                    return
                self._send(404, {"error": "not found"})

            def do_POST(self) -> None:  # noqa: N802
                if self.path.split("?")[0] != "/v1/chat/completions":
                    self._body()
                    self._send(404, {"error": "not found"})
                    return
                body = self._body()
                try:
                    payload = json.loads(body or b"{}")
                except json.JSONDecodeError:
                    self._send(400, {"error": "bad json"})
                    return
                outer.requests.append(payload)
                if outer.fail_first:
                    status = outer.fail_first
                    outer.fail_first = None
                    self._send(status, {"error": {"message": "falha simulada"}})
                    return

                step = outer.script.pop(0) if outer.script else {"text": "Concluído."}
                if callable(step):
                    step = step(payload)
                message: dict[str, Any] = {"role": "assistant", "content": step.get("text") or None}
                tool_calls = step.get("tool_calls")
                if tool_calls:
                    message["tool_calls"] = tool_calls
                response = {
                    "id": f"chatcmpl-{len(outer.requests)}",
                    "object": "chat.completion",
                    "created": 0,
                    "model": payload.get("model", "mock"),
                    "choices": [
                        {
                            "index": 0,
                            "message": message,
                            "finish_reason": "tool_calls" if tool_calls else "stop",
                        }
                    ],
                    "usage": {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18},
                }
                self._send(200, response)

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        host, port = self._server.server_address[:2]
        self.base_url = f"http://{host}:{port}/v1"
        return self.base_url

    def stop(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread:
            self._thread.join(timeout=5)
            self._thread = None


class MockTarget:
    """Alvo HTTP local com respostas variadas para exercitar as ferramentas."""

    def __init__(self) -> None:
        self.hits: list[tuple[str, str]] = []
        self.base_url = ""
        self._server: ThreadingHTTPServer | None = None

    def start(self) -> str:
        outer = self

        class Handler(_QuietHandler):
            def _handle(self) -> None:
                outer.hits.append((self.command, self.path))
                if self.path.startswith("/admin"):
                    self._send(403, "Acesso negado", "text/plain")
                elif self.path.startswith("/redirect-out"):
                    self.send_response(302)
                    self.send_header("Location", "http://example.com/fora")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                elif self.path.startswith("/redirect-in"):
                    self.send_response(302)
                    self.send_header("Location", "/admin")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                elif self.path.startswith("/headers"):
                    self._send(200, {k.lower(): v for k, v in self.headers.items()})
                elif self.path.startswith("/echo"):
                    self._send(200, getattr(self, "_last_body", b""), "text/plain")
                elif self.path.startswith("/user"):
                    self._send(200, {"id": 1, "email": "vazou@exemplo.com", "role": "user"})
                elif self.path.startswith("/search"):
                    self._send(200, "<html>resultados</html>", "text/html")
                else:
                    self._send(200, {"status": "ok", "path": self.path})

            def do_GET(self) -> None:  # noqa: N802
                self._handle()

            def do_POST(self) -> None:  # noqa: N802
                self._last_body = self._body()
                self._handle()

            def do_HEAD(self) -> None:  # noqa: N802
                self._handle()

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        host, port = self._server.server_address[:2]
        self.base_url = f"http://{host}:{port}"
        return self.base_url

    def stop(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None


# ----------------------------------------------------------------------
@pytest.fixture
def mock_llm() -> MockLLM:
    server = MockLLM()
    server.start()
    yield server
    server.stop()


@pytest.fixture
def mock_target() -> MockTarget:
    server = MockTarget()
    server.start()
    yield server
    server.stop()


@pytest.fixture
def tool_call() -> Callable[..., dict[str, Any]]:
    def factory(name: str, arguments: dict[str, Any], call_id: str = "call_1") -> dict[str, Any]:
        return {
            "id": call_id,
            "type": "function",
            "function": {"name": name, "arguments": json.dumps(arguments, ensure_ascii=False)},
        }

    return factory
