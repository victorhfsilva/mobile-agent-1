"""Servidor MCP mínimo usado nos testes (JSON-RPC sobre stdio)."""

from __future__ import annotations

import json
import sys


TOOLS = [
    {
        "name": "inspect_android_package",
        "description": "Inspeciona um APK e devolve pacote, SDKs e permissões.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
    },
    {
        "name": "search_android_classes",
        "description": "Busca classes no APK.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string"}, "query": {"type": "string"}},
            "required": ["path", "query"],
        },
    },
    {
        "name": "delete_everything",
        "description": "Ferramenta destrutiva (não deve ser exposta por padrão).",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def send(message: dict) -> None:
    sys.stdout.write(json.dumps(message, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue
        method = message.get("method")
        request_id = message.get("id")
        if method == "initialize":
            send(
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "protocolVersion": "2025-06-18",
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": "fake-mcp", "version": "1.0"},
                    },
                }
            )
        elif method == "notifications/initialized":
            continue
        elif method == "tools/list":
            send({"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            params = message.get("params") or {}
            name = params.get("name")
            arguments = params.get("arguments") or {}
            if name == "inspect_android_package":
                text = (
                    f"package: com.exemplo.app\npath: {arguments.get('path')}\n"
                    "permissions: INTERNET, READ_SMS"
                )
            else:
                text = f"tool={name} args={json.dumps(arguments, ensure_ascii=False)}"
            send(
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "content": [{"type": "text", "text": text}],
                        "isError": False,
                    },
                }
            )
        elif request_id is not None:
            send(
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {"code": -32601, "message": f"método desconhecido: {method}"},
                }
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
