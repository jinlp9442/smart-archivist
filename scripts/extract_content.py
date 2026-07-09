#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""兼容旧入口：读取文本文件，清洗并分类。新项目建议使用 run_pipeline.py。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from clean_content import clean_content, load_rules
from classify_content import classify_text


def process_content(text: str, source_info: dict | None = None) -> dict:
    clean_result = clean_content(text, load_rules())
    return classify_text(clean_result["clean_text"], source_info or {}, clean_result)


def main() -> None:
    parser = argparse.ArgumentParser(description="兼容旧版内容提取入口")
    parser.add_argument("text_file", help="文本文件路径")
    parser.add_argument("source_info_json", nargs="?", default="{}")
    args = parser.parse_args()
    text = Path(args.text_file).read_text(encoding="utf-8")
    try:
        source_info = json.loads(args.source_info_json)
    except json.JSONDecodeError:
        source_info = {}
    print(json.dumps(process_content(text, source_info), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
