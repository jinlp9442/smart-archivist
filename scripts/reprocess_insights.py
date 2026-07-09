#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""基于用户高亮与批注进行 AI 二次加工。"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from annotation_ai_context import (
    AIConfigurationError,
    build_mode_payload,
    call_openai_compatible,
    load_json,
)


RESULT_FIELD = {
    "organize_notes": "distilled_notes",
    "personal_summary": "personal_summary",
    "ask_my_notes": "answer",
}


def build_result(mode: str, payload: Dict[str, Any], result: str | None = None, error: str | None = None) -> Dict[str, Any]:
    output: Dict[str, Any] = {
        "schema_version": "1.0",
        "mode": mode,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "ai_configured": error is None,
        "context": payload["context"],
        "messages": payload["messages"],
    }
    if result is not None:
        output["result"] = result
        output[RESULT_FIELD[mode]] = result
    if error:
        output["error"] = error
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="批注驱动的 AI 二次加工")
    parser.add_argument("--document", required=True, help="文档 JSON")
    parser.add_argument("--annotations", required=True, help="批注 JSON")
    parser.add_argument("--mode", required=True, choices=["organize_notes", "personal_summary", "ask_my_notes"])
    parser.add_argument("--question", default="", help="ask_my_notes 模式的问题")
    parser.add_argument("--context-only", action="store_true", help="只生成上下文和 prompt，不调用 AI")
    parser.add_argument("--output", help="把结果写入 JSON 文件")
    args = parser.parse_args()

    if args.mode == "ask_my_notes" and not args.question.strip():
        raise SystemExit("ask_my_notes 需要提供 --question。")

    payload = build_mode_payload(load_json(args.document), load_json(args.annotations), args.mode, args.question)
    exit_code = 0

    if args.context_only:
        result = build_result(args.mode, payload, result=None, error=None)
        result["ai_configured"] = False
    else:
        try:
            text = call_openai_compatible(payload["messages"])
            result = build_result(args.mode, payload, result=text)
        except AIConfigurationError as exc:
            result = build_result(args.mode, payload, error=str(exc))
            exit_code = 2
        except Exception as exc:  # noqa: BLE001 - CLI 需要把 Provider 错误完整返回给调用方。
            result = build_result(args.mode, payload, error=str(exc))
            exit_code = 1

    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
