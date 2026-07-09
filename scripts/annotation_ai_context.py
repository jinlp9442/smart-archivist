#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""构建批注驱动的 AI 二次加工上下文与 Provider-Agnostic 调用层。"""

from __future__ import annotations

import argparse
import json
import os
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

SUPPORTED_MODES = {"organize_notes", "personal_summary", "ask_my_notes"}


class AIConfigurationError(RuntimeError):
    """AI Provider 未配置或配置不完整。"""


def load_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def normalize_annotations_payload(payload: Any) -> Dict[str, Any]:
    if isinstance(payload, list):
        return {"schema_version": "1.0", "doc_id": "", "annotations": payload}
    if isinstance(payload, dict) and isinstance(payload.get("annotations"), list):
        return payload
    if isinstance(payload, dict) and payload.get("annotation_id"):
        return {"schema_version": "1.0", "doc_id": payload.get("doc_id", ""), "annotations": [payload]}
    raise ValueError("annotations JSON 必须是数组、单条批注对象，或包含 annotations 数组的导出对象。")


def validate_annotations_export(payload: Dict[str, Any], expected_doc_id: str | None = None) -> None:
    if not isinstance(payload, dict):
        raise ValueError("批注导入内容必须是 JSON 对象。")
    if payload.get("schema_version") != "1.0":
        raise ValueError("批注 JSON 缺少 schema_version=1.0。")
    if "doc_id" not in payload:
        raise ValueError("批注 JSON 缺少 doc_id。")
    if not isinstance(payload.get("annotations"), list):
        raise ValueError("批注 JSON 缺少 annotations 数组。")
    if expected_doc_id and payload.get("doc_id") and payload.get("doc_id") != expected_doc_id:
        raise ValueError(f"doc_id 不一致：导入 {payload.get('doc_id')}，当前 {expected_doc_id}。")


def merge_annotations(existing: Iterable[Dict[str, Any]], incoming: Iterable[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    merged: List[Dict[str, Any]] = []
    seen = set()
    skipped = 0
    for annotation in list(existing) + list(incoming):
        annotation_id = annotation.get("annotation_id")
        if not annotation_id or annotation_id in seen:
            skipped += 1
            continue
        merged.append(annotation)
        seen.add(annotation_id)
    return merged, {"merged": len(merged), "skipped": skipped}


def include_for_ai(annotation: Dict[str, Any]) -> bool:
    return annotation.get("include_in_ai_context", True) is not False


def document_overview(document: Dict[str, Any]) -> Dict[str, Any]:
    content = document.get("content", {}) if isinstance(document.get("content"), dict) else {}
    analysis = document.get("analysis", {}) if isinstance(document.get("analysis"), dict) else {}
    metadata = document.get("metadata", {}) if isinstance(document.get("metadata"), dict) else {}
    source = metadata.get("source", {}) if isinstance(metadata.get("source"), dict) else {}

    return {
        "doc_id": document.get("doc_id") or metadata.get("doc_id") or "",
        "title": document.get("title") or content.get("title") or "未命名AI资料",
        "summary": document.get("summary") or content.get("summary") or "",
        "category": document.get("category") or analysis.get("category_path") or "",
        "tags": document.get("tags") or analysis.get("tags") or [],
        "source_path": document.get("source_path") or source.get("source_path", ""),
    }


def compact_annotation(annotation: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "annotation_id": annotation.get("annotation_id", ""),
        "doc_id": annotation.get("doc_id", ""),
        "anchor_type": annotation.get("anchor_type", "text"),
        "block_id": annotation.get("block_id", ""),
        "selected_text": annotation.get("selected_text", ""),
        "annotation_type": annotation.get("annotation_type", "highlight"),
        "highlight_type": annotation.get("highlight_type", "important"),
        "comment": annotation.get("comment", ""),
        "created_at": annotation.get("created_at", ""),
        "updated_at": annotation.get("updated_at", ""),
    }


def build_ai_context(document: Dict[str, Any], annotations: Iterable[Dict[str, Any]], question: str | None = None) -> Dict[str, Any]:
    selected = [compact_annotation(annotation) for annotation in annotations if include_for_ai(annotation)]
    return {
        "schema_version": "1.0",
        "built_at": datetime.now().isoformat(timespec="seconds"),
        "document": document_overview(document),
        "question": question or "",
        "annotations": selected,
    }


def prompt_output_contract(mode: str) -> str:
    if mode == "organize_notes":
        return """请严格输出 Markdown，并只包含以下标题：
# 我的核心观点

# 我关注最多的主题

# 仍待解决的问题

# 可以立即行动的事项

# 与原始资料的关键联系

# 值得继续探索的方向"""
    if mode == "personal_summary":
        return """请严格输出 Markdown，并只包含以下结构：
# 个人版摘要

## 我最关注的 3-5 个结论

## 与我已有思考的关联

## 我的疑问与分歧

## 可以用于实践的内容

## 下一步行动"""
    if mode == "ask_my_notes":
        return """请只根据 annotations 回答用户问题。回答必须引用相关 annotation_id，格式如“来源：ann_xxx”。如果批注信息不足，请原样返回：
当前个人批注中没有足够信息支持这个结论。"""
    raise ValueError(f"不支持的 mode：{mode}")


def build_prompt(mode: str, context: Dict[str, Any]) -> Dict[str, Any]:
    if mode not in SUPPORTED_MODES:
        raise ValueError(f"不支持的 mode：{mode}")
    system = (
        "你是 smart-archivist 的个人知识二次加工助手。"
        "你只能使用输入中的 document 与 annotations。"
        "不要使用外部常识假装来自用户笔记。"
        "不要输出空泛鼓励语，例如“很棒”“非常有启发”“值得深入思考”。"
        "所有判断都必须能回溯到 selected_text、comment、annotation_type 或 highlight_type。"
    )
    user = (
        prompt_output_contract(mode)
        + "\n\n以下是唯一可用上下文 JSON：\n```json\n"
        + json.dumps(context, ensure_ascii=False, indent=2)
        + "\n```"
    )
    return {
        "mode": mode,
        "context": context,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }


def ai_configured() -> bool:
    return bool(os.environ.get("AI_API_BASE") and os.environ.get("AI_API_KEY") and os.environ.get("AI_MODEL"))


def openai_compatible_url(base: str) -> str:
    base = base.rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return base + "/chat/completions"


def call_openai_compatible(messages: List[Dict[str, str]]) -> str:
    if not ai_configured():
        raise AIConfigurationError("AI 服务未配置。请设置 AI_API_BASE、AI_API_KEY、AI_MODEL。")

    payload = {
        "model": os.environ["AI_MODEL"],
        "messages": messages,
        "temperature": float(os.environ.get("AI_TEMPERATURE", "0.2")),
    }
    if os.environ.get("AI_MAX_TOKENS"):
        payload["max_tokens"] = int(os.environ["AI_MAX_TOKENS"])

    request = urllib.request.Request(
        openai_compatible_url(os.environ["AI_API_BASE"]),
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.environ['AI_API_KEY']}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=int(os.environ.get("AI_TIMEOUT", "60"))) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"AI 服务返回错误 {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"AI 服务连接失败：{exc.reason}") from exc

    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("AI 服务响应格式不符合 OpenAI-compatible chat completions。") from exc


def build_mode_payload(document: Dict[str, Any], annotations_payload: Any, mode: str, question: str | None = None) -> Dict[str, Any]:
    annotations = normalize_annotations_payload(annotations_payload).get("annotations", [])
    context = build_ai_context(document, annotations, question)
    return build_prompt(mode, context)


def main() -> None:
    parser = argparse.ArgumentParser(description="构建 smart-archivist 批注 AI Context")
    parser.add_argument("--document", required=True, help="文档 JSON")
    parser.add_argument("--annotations", required=True, help="批注 JSON")
    parser.add_argument("--mode", required=True, choices=sorted(SUPPORTED_MODES))
    parser.add_argument("--question", default="")
    args = parser.parse_args()

    payload = build_mode_payload(load_json(args.document), load_json(args.annotations), args.mode, args.question)
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
