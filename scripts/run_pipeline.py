#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""主入口：输入一个文件，完成提取、清洗、分类、生成文档和归档。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List

from ingest_file import extract_text_from_file
from clean_content import clean_content, load_rules
from classify_content import classify_text
from organize_files import load_config, organize_document

FORMAT_ALIASES = {
    "1": "markdown",
    "①": "markdown",
    "markdown": "markdown",
    "md": "markdown",
    "2": "html",
    "②": "html",
    "html": "html",
    "3": "docx",
    "③": "docx",
    "docx": "docx",
    "word": "docx",
    "都要": "all",
    "全部": "all",
    "全选": "all",
    "all": "all",
}
ALLOWED_FORMATS = ["markdown", "html", "docx"]


def normalize_formats(formats: List[str] | None) -> List[str]:
    """把用户输入的数字、中文选项或别名转换为标准格式列表。"""
    if not formats:
        raise ValueError("未指定输出格式。请先选择：① markdown ② html ③ docx，可多选。")

    normalized: List[str] = []
    raw = " ".join(formats).replace("，", " ").replace(",", " ").replace("、", " ").replace("和", " ").split()
    # 兼容“13”“1&3”等紧凑写法
    expanded: List[str] = []
    for item in raw:
        compact = item.replace("+", "").replace("&", "").strip().lower()
        if compact in {"13", "31"}:
            expanded.extend(["1", "3"])
        elif compact in {"12", "21"}:
            expanded.extend(["1", "2"])
        elif compact in {"23", "32"}:
            expanded.extend(["2", "3"])
        elif compact in {"123", "132", "213", "231", "312", "321"}:
            expanded.extend(["1", "2", "3"])
        else:
            expanded.append(compact)

    for item in expanded:
        mapped = FORMAT_ALIASES.get(item, item)
        if mapped == "all":
            return ALLOWED_FORMATS.copy()
        if mapped not in ALLOWED_FORMATS:
            raise ValueError(f"不支持的输出格式：{item}。可选：markdown、html、docx。")
        if mapped not in normalized:
            normalized.append(mapped)

    if not normalized:
        raise ValueError("未识别到有效输出格式。请使用 1/2/3 或 markdown/html/docx。")
    return normalized


def prompt_for_formats() -> List[str]:
    """命令行交互式询问输出格式。"""
    if not sys.stdin.isatty():
        raise ValueError("未指定输出格式。请在命令中加入 --formats markdown/html/docx，可多选。")
    print("你想用哪种格式保存？可多选：")
    print("① Markdown：适合长期维护和知识库检索")
    print("② HTML：适合阅读和分享")
    print("③ DOCX：适合提交、打印或正式转发")
    answer = input("请输入数字或格式名，例如 1 3、markdown html、都要：").strip()
    return normalize_formats([answer])


def run_pipeline(input_file: str, base_path: str | None = None, formats: List[str] | None = None, no_backup: bool = False) -> dict:
    config = load_config()
    base_path = base_path or config.get("base_path", "./AI资料库")
    formats = normalize_formats(formats)

    raw_text, source_meta = extract_text_from_file(input_file)
    clean_result = clean_content(raw_text, load_rules())
    data = classify_text(clean_result["clean_text"], source_meta, clean_result)
    archive_result = organize_document(data, base_path, formats, source_file=input_file, backup=not no_backup)

    return {
        "title": data.get("content", {}).get("title"),
        "category": data.get("analysis", {}).get("category_path"),
        "tags": data.get("analysis", {}).get("tags"),
        "quality": data.get("analysis", {}).get("quality"),
        "formats": formats,
        "cleaning": {
            "removed_line_count": clean_result.get("removed_line_count"),
            "duplicate_line_count": clean_result.get("duplicate_line_count"),
        },
        "archive": archive_result,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="AI 干货资料整理主入口")
    parser.add_argument("input_file", help="待整理文件路径")
    parser.add_argument("--base-path", help="资料库根目录，默认读取 config.example.json")
    parser.add_argument("--formats", nargs="+", default=None)
    parser.add_argument("--no-backup", action="store_true", help="不备份原始文件")
    args = parser.parse_args()

    formats = normalize_formats(args.formats) if args.formats else prompt_for_formats()
    result = run_pipeline(args.input_file, args.base_path, formats, args.no_backup)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
