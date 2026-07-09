#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HTML Reader 的本地轻量 AI 接口服务。"""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict

from annotation_ai_context import AIConfigurationError, build_mode_payload, call_openai_compatible

PATH_TO_MODE = {
    "/api/organize-notes": "organize_notes",
    "/api/personal-summary": "personal_summary",
    "/api/ask-my-notes": "ask_my_notes",
}


class ReaderRequestHandler(BaseHTTPRequestHandler):
    server_version = "smart-archivist-reader/2.0.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003 - BaseHTTPRequestHandler API
        print("%s - - [%s] %s" % (self.client_address[0], self.log_date_time_string(), format % args))

    def end_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        super().end_headers()

    def do_OPTIONS(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        self.send_response(204)
        self.end_headers()

    def read_json(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        return json.loads(raw or "{}")

    def json_response(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        mode = PATH_TO_MODE.get(self.path)
        if not mode:
            self.json_response(404, {"error": "Unknown endpoint"})
            return

        try:
            request_payload = self.read_json()
            document = request_payload.get("document") or {}
            annotations = request_payload.get("annotations") or []
            if not annotations:
                self.json_response(400, {"error": "当前没有允许进入 AI 分析的批注。"})
                return
            question = request_payload.get("question") or ""
            if mode == "ask_my_notes" and not question.strip():
                self.json_response(400, {"error": "ask_my_notes 需要提供 question。"})
                return

            annotations_payload = {
                "schema_version": "1.0",
                "doc_id": document.get("doc_id", ""),
                "annotations": annotations,
            }
            prompt_payload = build_mode_payload(document, annotations_payload, mode, question)
            result = call_openai_compatible(prompt_payload["messages"])
            self.json_response(200, {
                "schema_version": "1.0",
                "mode": mode,
                "result": result,
                "context": prompt_payload["context"],
            })
        except AIConfigurationError as exc:
            self.json_response(503, {
                "error": str(exc),
                "ai_configured": False,
            })
        except json.JSONDecodeError:
            self.json_response(400, {"error": "请求体不是合法 JSON。"})
        except Exception as exc:  # noqa: BLE001 - 本地服务需要把错误返回前端显示。
            self.json_response(500, {"error": str(exc)})


def main() -> None:
    parser = argparse.ArgumentParser(description="启动 smart-archivist HTML Reader 本地 AI 服务")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), ReaderRequestHandler)
    print(f"smart-archivist reader server listening on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nreader server stopped")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
