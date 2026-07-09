#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统一文件读取入口。

支持 txt/md/docx/xlsx/pdf/图片。图片 OCR、PDF 读取依赖可选库；缺少依赖时给出清晰错误。
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Tuple

TEXT_EXTS = {".txt", ".md", ".markdown", ".csv", ".json", ".yaml", ".yml"}
DOCX_EXTS = {".docx"}
XLSX_EXTS = {".xlsx"}
PDF_EXTS = {".pdf"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def read_text_file(path: Path) -> str:
    """按常见编码读取纯文本。"""
    for enc in ("utf-8", "utf-8-sig", "gb18030", "gbk"):
        try:
            return path.read_text(encoding=enc)
        except UnicodeDecodeError:
            continue
    return path.read_text(encoding="utf-8", errors="ignore")


def read_docx(path: Path) -> str:
    try:
        from docx import Document
    except ImportError as exc:
        raise RuntimeError("读取 docx 需要安装 python-docx：pip install python-docx") from exc

    doc = Document(str(path))
    parts = []
    for para in doc.paragraphs:
        if para.text.strip():
            parts.append(para.text.strip())
    for table in doc.tables:
        for row in table.rows:
            cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
            if any(cells):
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def read_xlsx(path: Path) -> str:
    try:
        import openpyxl
    except ImportError as exc:
        raise RuntimeError("读取 xlsx 需要安装 openpyxl：pip install openpyxl") from exc

    wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
    chunks = []
    for ws in wb.worksheets:
        chunks.append(f"# Sheet: {ws.title}")
        for row in ws.iter_rows(values_only=True):
            values = [str(v).strip() if v is not None else "" for v in row]
            if any(values):
                chunks.append(" | ".join(values).rstrip(" |"))
    wb.close()
    return "\n".join(chunks)


def read_pdf(path: Path) -> str:
    try:
        import pdfplumber
    except ImportError as exc:
        raise RuntimeError("读取 PDF 需要安装 pdfplumber：pip install pdfplumber。扫描版 PDF 建议先 OCR。") from exc

    chunks = []
    with pdfplumber.open(str(path)) as pdf:
        for idx, page in enumerate(pdf.pages, 1):
            text = page.extract_text() or ""
            if text.strip():
                chunks.append(f"# Page {idx}\n{text.strip()}")
    if not chunks:
        raise RuntimeError("未从 PDF 中提取到文本，可能是扫描版 PDF，请先 OCR 后再整理。")
    return "\n\n".join(chunks)


def read_image(path: Path) -> str:
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ImportError as exc:
        raise RuntimeError("图片 OCR 需要安装 rapidocr-onnxruntime：pip install rapidocr-onnxruntime") from exc

    ocr = RapidOCR()
    result, _ = ocr(str(path))
    if not result:
        return ""
    return "\n".join([line[1] for line in result if len(line) >= 2 and line[1]])


def extract_text_from_file(file_path: str | Path) -> Tuple[str, Dict[str, Any]]:
    path = Path(file_path).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"文件不存在：{path}")

    ext = path.suffix.lower()
    if ext in TEXT_EXTS:
        text = read_text_file(path)
        source_type = "text"
    elif ext in DOCX_EXTS:
        text = read_docx(path)
        source_type = "docx"
    elif ext in XLSX_EXTS:
        text = read_xlsx(path)
        source_type = "xlsx"
    elif ext in PDF_EXTS:
        text = read_pdf(path)
        source_type = "pdf"
    elif ext in IMAGE_EXTS:
        text = read_image(path)
        source_type = "image"
    else:
        raise RuntimeError(f"暂不支持该格式：{ext}。建议转为 txt/md/docx/xlsx/pdf 后再处理。")

    metadata = {
        "source_path": str(path),
        "source_name": path.name,
        "source_type": source_type,
        "extracted_at": datetime.now().isoformat(timespec="seconds"),
        "char_count": len(text),
    }
    return text, metadata


def main() -> None:
    parser = argparse.ArgumentParser(description="提取文件文本内容")
    parser.add_argument("file", help="输入文件路径")
    parser.add_argument("--text-only", action="store_true", help="只输出纯文本，不输出 JSON")
    args = parser.parse_args()

    try:
        text, metadata = extract_text_from_file(args.file)
        if args.text_only:
            print(text)
        else:
            print(json.dumps({"text": text, "metadata": metadata}, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
