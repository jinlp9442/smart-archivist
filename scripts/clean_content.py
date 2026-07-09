#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""内容清洗：删除社媒口水话、引流话术、重复段落，同时尽量保留工具名、Prompt 和参数。"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
DEFAULT_RULE_PATH = ROOT_DIR / "references" / "filter_rules.json"


def load_rules(rule_path: str | Path | None = None) -> Dict[str, Any]:
    path = Path(rule_path) if rule_path else DEFAULT_RULE_PATH
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"remove_phrases": [], "remove_line_patterns": [], "preserve_keywords": [], "time_sensitive_keywords": []}


def normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def should_preserve_line(line: str, preserve_keywords: List[str]) -> bool:
    return any(keyword and keyword.lower() in line.lower() for keyword in preserve_keywords)


def clean_content(text: str, rules: Dict[str, Any] | None = None) -> Dict[str, Any]:
    rules = rules or load_rules()
    original = text or ""
    text = normalize_text(original)

    remove_phrases = rules.get("remove_phrases", [])
    remove_patterns = [re.compile(p) for p in rules.get("remove_line_patterns", [])]
    preserve_keywords = rules.get("preserve_keywords", [])

    removed_lines = []
    cleaned_lines = []
    for raw_line in text.split("\n"):
        line = raw_line.strip()
        if not line:
            cleaned_lines.append("")
            continue

        preserve = should_preserve_line(line, preserve_keywords)
        hit_pattern = any(p.search(line) for p in remove_patterns)
        hit_phrase = any(phrase in line for phrase in remove_phrases)

        if (hit_pattern or hit_phrase) and not preserve:
            removed_lines.append(line)
            continue

        # 对保留下来的行做轻量短语删除；即使包含工具名，也可以删除“宝子们/关注我”等噪音短语。
        for phrase in remove_phrases:
            line = line.replace(phrase, "")
        line = re.sub(r"[，,！!。；;：:、]{2,}", "，", line)
        line = re.sub(r"^[，,！!。；;：:、\s]+|[，,！!。；;：:、\s]+$", "", line)
        line = re.sub(r"\s{2,}", " ", line).strip()
        if line:
            cleaned_lines.append(line)

    # 段落级去重
    seen = set()
    deduped = []
    duplicate_count = 0
    for paragraph in "\n".join(cleaned_lines).split("\n"):
        p = paragraph.strip()
        if not p:
            if deduped and deduped[-1] != "":
                deduped.append("")
            continue
        key = re.sub(r"\s+", "", p.lower())
        if key in seen:
            duplicate_count += 1
            continue
        seen.add(key)
        deduped.append(p)

    cleaned = normalize_text("\n".join(deduped))
    return {
        "clean_text": cleaned,
        "original_char_count": len(original),
        "clean_char_count": len(cleaned),
        "removed_line_count": len(removed_lines),
        "duplicate_line_count": duplicate_count,
        "removed_examples": removed_lines[:10],
    }


def read_input(path: str) -> str:
    p = Path(path)
    if p.exists():
        return p.read_text(encoding="utf-8")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="清洗 AI 干货资料文本")
    parser.add_argument("input", help="输入文本文件路径，或直接传入文本")
    parser.add_argument("--rules", help="过滤规则 JSON 路径")
    parser.add_argument("--text-only", action="store_true", help="只输出清洗后的文本")
    args = parser.parse_args()

    text = read_input(args.input)
    result = clean_content(text, load_rules(args.rules))
    if args.text_only:
        print(result["clean_text"])
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
