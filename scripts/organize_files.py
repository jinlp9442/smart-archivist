#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按分类归档整理结果，生成文档、元数据、原始文件备份和 README 索引。"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from generate_document import safe_filename, write_outputs

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
CONFIG_PATH = ROOT_DIR / "references" / "config.example.json"

CATEGORIES = {
    "01_AI工具教程": ["ChatGPT", "Claude", "Gemini", "Kimi", "Midjourney", "Cursor", "其他工具"],
    "02_Prompt提示词": ["写作提示词", "产品经理提示词", "论文提示词", "绘图提示词", "代码提示词"],
    "03_AI工作流": ["办公提效", "内容创作", "数据分析", "简历求职", "学习研究"],
    "04_AI资源合集": ["免费工具", "网站导航", "插件扩展", "模型资源"],
    "05_AI案例灵感": ["产品案例", "商业案例", "设计案例", "爆款案例"],
    "99_待整理": ["待确认"],
}


FORMAT_ALIASES = {
    "1": "markdown", "①": "markdown", "markdown": "markdown", "md": "markdown",
    "2": "html", "②": "html", "html": "html",
    "3": "docx", "③": "docx", "docx": "docx", "word": "docx",
    "都要": "all", "全部": "all", "全选": "all", "all": "all",
}
ALLOWED_FORMATS = ["markdown", "html", "docx"]


def normalize_formats(formats: List[str] | None) -> List[str]:
    if not formats:
        raise ValueError("未指定输出格式。请先选择：① markdown ② html ③ docx，可多选。")
    normalized: List[str] = []
    raw = " ".join(formats).replace("，", " ").replace(",", " ").replace("、", " ").replace("和", " ").split()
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
    return normalized


def prompt_for_formats() -> List[str]:
    if not sys.stdin.isatty():
        raise ValueError("未指定输出格式。请在命令中加入 --formats markdown/html/docx，可多选。")
    print("你想用哪种格式保存？可多选：")
    print("① Markdown：适合长期维护和知识库检索")
    print("② HTML：适合阅读和分享")
    print("③ DOCX：适合提交、打印或正式转发")
    answer = input("请输入数字或格式名，例如 1 3、markdown html、都要：").strip()
    return normalize_formats([answer])


def load_config(path: str | Path | None = None) -> Dict[str, Any]:
    p = Path(path) if path else CONFIG_PATH
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"base_path": "./AI资料库", "default_formats": [], "format_selection_required": True, "backup_original": True}


def ensure_tree(base_path: str | Path) -> None:
    base = Path(base_path)
    for category, subs in CATEGORIES.items():
        (base / category).mkdir(parents=True, exist_ok=True)
        for sub in subs:
            (base / category / sub).mkdir(parents=True, exist_ok=True)


def unique_basename(target_dir: Path, basename: str) -> str:
    stem = basename
    existing = set()
    for p in target_dir.glob(f"{stem}*.*"):
        existing.add(p.stem)
    if stem not in existing:
        return stem
    i = 2
    while f"{stem}_{i}" in existing:
        i += 1
    return f"{stem}_{i}"


def choose_target_dir(base_path: str | Path, data: Dict[str, Any]) -> Path:
    analysis = data.get("analysis", {})
    category = analysis.get("category", "99_待整理")
    subcategory = analysis.get("subcategory", "待确认")
    if category not in CATEGORIES:
        category = "99_待整理"
        subcategory = "待确认"
    if subcategory not in CATEGORIES[category]:
        subcategory = CATEGORIES[category][0]
    return Path(base_path) / category / subcategory


def backup_original(source_path: str | None, target_dir: Path, basename: str) -> str | None:
    if not source_path:
        return None
    src = Path(source_path)
    if not src.exists():
        return None
    dst = target_dir / f"{basename}_original{src.suffix}"
    shutil.copy2(src, dst)
    return str(dst)


def update_index(base_path: str | Path) -> str:
    base = Path(base_path)
    lines = [
        "# AI资料库索引",
        "",
        f"> 最后更新：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
    ]
    for category, subs in CATEGORIES.items():
        category_dir = base / category
        md_files = list(category_dir.rglob("*.md")) if category_dir.exists() else []
        lines += [f"## {category}", "", f"文件数量：{len(md_files)}", ""]
        for sub in subs:
            sub_dir = category_dir / sub
            sub_files = sorted(sub_dir.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True) if sub_dir.exists() else []
            lines.append(f"### {sub}（{len(sub_files)}）")
            if sub_files:
                for f in sub_files[:8]:
                    rel = f.relative_to(base).as_posix()
                    title = f.stem
                    try:
                        first = f.read_text(encoding="utf-8").splitlines()
                        for line in first:
                            if line.startswith("# "):
                                title = line[2:].strip()
                                break
                    except Exception:
                        pass
                    lines.append(f"- [{title}]({rel})")
            else:
                lines.append("- 暂无")
            lines.append("")
    index_path = base / "README.md"
    index_path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    return str(index_path)


def organize_document(data: Dict[str, Any], base_path: str | Path, formats: List[str], source_file: str | None = None, backup: bool = True) -> Dict[str, Any]:
    ensure_tree(base_path)
    target_dir = choose_target_dir(base_path, data)
    title = data.get("content", {}).get("title", "未命名AI资料")
    date_prefix = datetime.now().strftime("%Y%m%d")
    raw_basename = f"{date_prefix}_{safe_filename(title, 42)}"
    basename = unique_basename(target_dir, raw_basename)

    files = write_outputs(data, target_dir, formats=[*formats, "json"], basename=basename)
    original = backup_original(source_file, target_dir, basename) if backup else None
    if original:
        files["original"] = original

    index = update_index(base_path)
    return {
        "category": data.get("analysis", {}).get("category"),
        "subcategory": data.get("analysis", {}).get("subcategory"),
        "target_dir": str(target_dir),
        "basename": basename,
        "files": files,
        "index": index,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="归档 AI 干货整理结果")
    parser.add_argument("data_json", help="classify_content.py 生成的数据 JSON")
    parser.add_argument("--base-path", help="资料库根目录")
    parser.add_argument("--source-file", help="原始文件路径，用于备份")
    parser.add_argument("--formats", nargs="+", default=None)
    parser.add_argument("--no-backup", action="store_true", help="不备份原始文件")
    args = parser.parse_args()

    config = load_config()
    base_path = args.base_path or config.get("base_path", "./AI资料库")
    formats = normalize_formats(args.formats) if args.formats else prompt_for_formats()
    data = json.loads(Path(args.data_json).read_text(encoding="utf-8"))
    result = organize_document(data, base_path, formats, args.source_file, backup=not args.no_backup)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
