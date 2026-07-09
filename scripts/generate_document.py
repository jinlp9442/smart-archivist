#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把结构化整理结果生成 Markdown / HTML / Word 文档。"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
ASSET_DIR = ROOT_DIR / "assets"
DOC_VERSION = "v1"


def safe_filename(name: str, max_len: int = 60) -> str:
    name = re.sub(r"[\\/:*?\"<>|]", "_", name).strip().strip(".")
    name = re.sub(r"\s+", "_", name)
    return (name[:max_len] or "未命名AI资料")


def bullet_list(items: Iterable[str], empty: str = "- 暂未提取到明确内容") -> str:
    items = [str(i).strip() for i in items if str(i).strip()]
    if not items:
        return empty
    return "\n".join(f"- {i}" for i in items)


def ordered_list(items: Iterable[str], empty: str = "暂未提取到明确步骤。") -> str:
    items = [str(i).strip() for i in items if str(i).strip()]
    if not items:
        return empty
    return "\n".join(f"{idx}. {item}" for idx, item in enumerate(items, 1))


def quality_to_markdown(quality: Dict[str, str]) -> str:
    if not quality:
        return "- 暂未生成质量判断"
    return "\n".join(f"- {k}：{v}" for k, v in quality.items())


def stable_hash(value: str, length: int = 12) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:length]


def ensure_document_metadata(data: Dict[str, Any]) -> Dict[str, Any]:
    """补齐稳定文档身份与阅读加工状态，供 HTML 阅读器和 JSON 元数据复用。"""
    metadata = data.setdefault("metadata", {})
    content = data.setdefault("content", {})
    source = metadata.get("source", {}) if isinstance(metadata.get("source"), dict) else {}

    title = content.get("title", "未命名AI资料")
    source_path = source.get("source_path") or source.get("path") or ""
    raw_text = content.get("clean_text") or content.get("excerpt") or json.dumps(content, ensure_ascii=False, sort_keys=True)
    fingerprint = "\n".join([str(source_path), str(title), stable_hash(str(raw_text), 24)])

    metadata.setdefault("doc_id", f"doc_{stable_hash(fingerprint)}")
    metadata.setdefault("doc_version", DOC_VERSION)
    metadata.setdefault("reading_status", "unread")
    metadata.setdefault("personal_summary", "")
    metadata.setdefault("distilled_notes", "")
    metadata.setdefault("ai_results", {})
    return data


def read_asset(name: str) -> str:
    path = ASSET_DIR / name
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def html_attr(value: str) -> str:
    return html.escape(str(value), quote=True)


def json_for_script(value: Dict[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2).replace("</", "<\\/")


def prompts_to_markdown(prompts: List[str], urls: List[str]) -> str:
    chunks = []
    for i, prompt in enumerate(prompts, 1):
        chunks.append(f"### Prompt / 配置 {i}\n\n```text\n{prompt.strip()}\n```")
    if urls:
        chunks.append("### 相关链接\n\n" + bullet_list(urls))
    return "\n\n".join(chunks) if chunks else "暂未提取到明确的 Prompt、参数、配置或链接。"


def infer_scenarios(data: Dict[str, Any]) -> List[str]:
    text = data.get("content", {}).get("clean_text", "")
    tags = data.get("analysis", {}).get("tags", [])
    scenarios = []
    mapping = {
        "#论文": "论文写作、文献整理、开题汇报",
        "#简历": "简历优化、求职投递、面试准备",
        "#PPT": "PPT 制作、路演汇报、课程展示",
        "#编程": "代码生成、调试、开发辅助",
        "#数据分析": "数据清洗、统计分析、可视化",
        "#产品经理": "需求分析、PRD 撰写、原型设计",
        "#绘图": "海报设计、图片生成、视觉创作",
        "#写作": "文案生成、文章改写、内容创作",
    }
    for tag, desc in mapping.items():
        if tag in tags or tag.lstrip("#") in text:
            scenarios.append(desc)
    if not scenarios:
        scenarios.append("AI 工具学习与个人知识库归档")
    return scenarios[:5]


def generate_markdown(data: Dict[str, Any]) -> str:
    meta = data.get("metadata", {})
    analysis = data.get("analysis", {})
    content = data.get("content", {})
    source = meta.get("source", {}) if isinstance(meta.get("source"), dict) else {}

    title = content.get("title", "未命名AI资料")
    tags = analysis.get("tags", [])
    category_path = analysis.get("category_path") or f"{analysis.get('category', '99_待整理')}/{analysis.get('subcategory', '待确认')}"
    status = meta.get("status", "待验证")
    collected_at = meta.get("processed_at", datetime.now().isoformat(timespec="seconds"))[:10]

    prompt_md = prompts_to_markdown(content.get("prompt_blocks", []), content.get("urls", []))
    excerpt = content.get("excerpt") or content.get("clean_text", "")[:1800]

    md = f"""---
title: {title}
category: {category_path}
tags: {tags}
source_type: {source.get('source_type', 'text')}
source_path: {source.get('source_path', '')}
collected_at: {collected_at}
status: {status}
---

# {title}

## 一句话总结

{content.get('summary', '暂未生成摘要。')}

## 适用场景

{bullet_list(infer_scenarios(data))}

## 核心方法 / 操作步骤

{ordered_list(content.get('key_points', []))}

## Prompt / 参数 / 配置

{prompt_md}

## 注意事项

{bullet_list(build_notes(data))}

## 资料判断

{quality_to_markdown(analysis.get('quality', {}))}

## 原始资料摘录

```text
{excerpt.strip()}
```
"""
    return md.strip() + "\n"


def build_notes(data: Dict[str, Any]) -> List[str]:
    notes = []
    analysis = data.get("analysis", {})
    meta = data.get("metadata", {})
    quality = analysis.get("quality", {})
    if "#待验证" in analysis.get("tags", []):
        notes.append("该资料默认标记为待验证，正式使用前建议核对工具入口、版本和实际效果。")
    if "#可能过期" in analysis.get("tags", []) or quality.get("时效风险") == "高":
        notes.append("内容涉及价格、免费额度、版本或入口，存在过期风险。")
    clean_stats = meta.get("clean_stats", {})
    if clean_stats.get("removed_line_count"):
        notes.append(f"整理时已删除 {clean_stats.get('removed_line_count')} 行口水话或引流内容。")
    if analysis.get("confidence", 1) < 0.5:
        notes.append("分类置信度较低，建议人工确认分类和标题。")
    return notes or ["未发现明显风险，仍建议在正式使用前快速复核。"]


def slugify_section(title: str, index: int) -> str:
    ascii_part = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    if ascii_part:
        return f"section-{index}-{ascii_part[:24]}"
    return f"section-{index}-{stable_hash(title, 6)}"


def build_html_sections(data: Dict[str, Any]) -> Tuple[str, List[Dict[str, str]]]:
    content = data.get("content", {})
    analysis = data.get("analysis", {})
    block_counter = 0
    toc: List[Dict[str, str]] = []

    def next_block_id() -> str:
        nonlocal block_counter
        block_counter += 1
        return f"block_{block_counter:03d}"

    def annotatable(tag: str, text: str, anchor_kind: str, class_name: str = "") -> str:
        block_id = next_block_id()
        classes = "annotatable-block"
        if class_name:
            classes += f" {class_name}"
        escaped = html.escape(str(text).strip())
        if tag == "pre":
            return (
                f'<pre class="{classes}" data-block-id="{block_id}" '
                f'data-anchor-kind="{html_attr(anchor_kind)}"><code>{escaped}</code></pre>'
            )
        return (
            f'<{tag} class="{classes}" data-block-id="{block_id}" '
            f'data-anchor-kind="{html_attr(anchor_kind)}">{escaped}</{tag}>'
        )

    def section(title: str, body: List[str], index: int) -> str:
        section_id = slugify_section(title, index)
        toc.append({"id": section_id, "title": title})
        return (
            f'<section class="kb-section" id="{section_id}">\n'
            f"  <h2>{html.escape(title)}</h2>\n"
            f"  {chr(10).join(body)}\n"
            f"</section>"
        )

    sections: List[str] = []
    sections.append(section("一句话总结", [
        annotatable("p", content.get("summary", "暂未生成摘要。"), "summary")
    ], 1))

    scenario_items = [annotatable("li", item, "scenario") for item in infer_scenarios(data)]
    sections.append(section("适用场景", [f"<ul>{''.join(scenario_items)}</ul>"], 2))

    key_points = content.get("key_points", [])
    if key_points:
        step_items = [annotatable("li", item, "method-step", "method-step") for item in key_points]
        method_body = [f"<ol>{''.join(step_items)}</ol>"]
    else:
        method_body = [annotatable("p", "暂未提取到明确步骤。", "method-step")]
    sections.append(section("核心方法 / 操作步骤", method_body, 3))

    prompt_body: List[str] = []
    for index, prompt in enumerate(content.get("prompt_blocks", []), 1):
        prompt_body.append(f"<h3>Prompt / 配置 {index}</h3>")
        prompt_body.append(annotatable("pre", prompt, "prompt-block", "prompt-block"))
    urls = content.get("urls", [])
    if urls:
        prompt_body.append("<h3>相关链接</h3>")
        prompt_body.append("<ul>" + "".join(annotatable("li", url, "url") for url in urls) + "</ul>")
    if not prompt_body:
        prompt_body.append(annotatable("p", "暂未提取到明确的 Prompt、参数、配置或链接。", "prompt-block"))
    sections.append(section("Prompt / 参数 / 配置", prompt_body, 4))

    notes = build_notes(data)
    sections.append(section("注意事项", ["<ul>" + "".join(annotatable("li", note, "note") for note in notes) + "</ul>"], 5))

    quality = analysis.get("quality", {})
    if quality:
        rows = "".join(
            f"<tr><th>{html.escape(str(k))}</th><td>{html.escape(str(v))}</td></tr>"
            for k, v in quality.items()
        )
        quality_body = [f'<table class="quality-table"><tbody>{rows}</tbody></table>']
    else:
        quality_body = [annotatable("p", "暂未生成质量判断。", "quality")]
    sections.append(section("资料判断", quality_body, 6))

    excerpt = content.get("excerpt") or content.get("clean_text", "")[:1800]
    sections.append(section("原始资料摘录", [
        annotatable("pre", excerpt.strip(), "excerpt", "excerpt-block")
    ], 7))

    return "\n\n".join(sections), toc


def build_reader_metadata(data: Dict[str, Any], toc: List[Dict[str, str]]) -> Dict[str, Any]:
    meta = data.get("metadata", {})
    content = data.get("content", {})
    analysis = data.get("analysis", {})
    source = meta.get("source", {}) if isinstance(meta.get("source"), dict) else {}
    return {
        "doc_id": meta.get("doc_id"),
        "doc_version": meta.get("doc_version", DOC_VERSION),
        "reading_status": meta.get("reading_status", "unread"),
        "title": content.get("title", "未命名AI资料"),
        "summary": content.get("summary", ""),
        "category": analysis.get("category_path", ""),
        "tags": analysis.get("tags", []),
        "source_path": source.get("source_path", ""),
        "source_type": source.get("source_type", "text"),
        "processed_at": meta.get("processed_at", ""),
        "toc": toc,
    }


def generate_html(data: Dict[str, Any]) -> str:
    data = ensure_document_metadata(data)
    title = data.get("content", {}).get("title", "未命名AI资料")
    meta = data.get("metadata", {})
    analysis = data.get("analysis", {})
    category_path = analysis.get("category_path", "99_待整理/待确认")
    tags = analysis.get("tags", [])[:6]
    collected_at = (meta.get("processed_at") or datetime.now().isoformat(timespec="seconds"))[:10]
    article_html, toc = build_html_sections(data)
    reader_meta = build_reader_metadata(data, toc)

    css = read_asset("reader.css")
    reader_js = read_asset("reader.js")
    annotation_js = read_asset("annotation.js")
    insight_js = read_asset("insight-panel.js")

    tags_html = "".join(f'<span class="tag">{html.escape(str(tag))}</span>' for tag in tags)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
{css}
</style>
</head>
<body>
<script id="reader-document-data" type="application/json">{json_for_script(reader_meta)}</script>

<button class="toc-mobile-btn" type="button" aria-label="目录" data-action="toggle-mobile-sidebar">☰</button>
<button class="thought-mobile-btn" type="button" aria-label="我的思考" data-action="toggle-insight-panel">✎</button>
<div class="sidebar-overlay" data-action="close-mobile-sidebar"></div>

<aside class="sidebar" id="sidebar" aria-label="文档目录">
  <button class="sidebar-toggle" type="button" title="展开/收起目录" aria-label="展开/收起目录" data-action="toggle-sidebar">
    <span class="toggle-icon-collapsed">▶</span>
    <span class="toggle-icon-expanded">◀</span>
  </button>
  <div class="sidebar-inner">
    <div class="sidebar-header">
      <span class="sidebar-title">目录</span>
      <button class="sidebar-close" type="button" aria-label="关闭目录" data-action="close-mobile-sidebar">×</button>
    </div>
    <nav class="sidebar-nav" id="sidebarNav"></nav>
  </div>
  <nav class="sidebar-dots" id="sidebarDots" aria-label="目录快捷点"></nav>
</aside>

<button class="theme-toggle" type="button" aria-label="切换主题" data-action="toggle-theme">◐</button>

<div class="main-wrapper">
  <div class="reader-layout">
    <main id="reader-content" class="reader-content">
      <article id="reader-article" data-doc-id="{html_attr(meta.get('doc_id', ''))}" data-doc-version="{html_attr(meta.get('doc_version', DOC_VERSION))}">
        <header class="hero" id="top">
          <div class="hero-kicker">{html.escape(category_path)}</div>
          <h1>{html.escape(title)}</h1>
          <p class="hero-summary">{html.escape(data.get("content", {}).get("summary", "暂未生成摘要。"))}</p>
          <div class="hero-meta">
            <span>{html.escape(collected_at)}</span>
            <span>{html.escape(category_path)}</span>
            <span class="reader-status" data-reader-status>待阅读</span>
          </div>
          <div class="tag-row">{tags_html}</div>
        </header>
        {article_html}
      </article>
      <footer class="footer">Generated by smart-archivist v2.0.0</footer>
      <a class="back-top" href="#top" aria-label="回到顶部">↑</a>
    </main>

    <aside id="insight-panel" class="insight-panel" aria-label="我的思考">
      <header class="insight-header">
        <div>
          <h2>我的思考</h2>
          <p data-annotation-count>0 条批注</p>
        </div>
        <button class="panel-collapse" type="button" aria-label="收起我的思考" data-action="collapse-insight-panel">›</button>
      </header>
      <div class="panel-tools">
        <button type="button" data-ai-action="organize_notes">整理我的思考</button>
        <button type="button" data-ai-action="personal_summary">生成个人版总结</button>
        <button type="button" data-ai-action="build_context">生成 AI Context</button>
      </div>
      <div class="ask-box">
        <textarea id="askMyNotesInput" rows="2" placeholder="仅与我的批注对话"></textarea>
        <button type="button" data-ai-action="ask_my_notes">提问</button>
      </div>
      <div class="import-export-row">
        <button type="button" data-action="export-annotations">导出批注</button>
        <button type="button" data-action="import-annotations">导入批注</button>
        <input id="annotationImportInput" type="file" accept="application/json,.json" hidden>
      </div>
      <div class="filter-row" id="annotationFilters"></div>
      <div id="annotationList" class="annotation-list"></div>
      <section id="aiResultPanel" class="ai-result-panel" hidden>
        <header>
          <h3>AI 二次加工</h3>
          <button type="button" data-action="clear-ai-result" aria-label="清空结果">×</button>
        </header>
        <div id="aiResult" class="ai-result"></div>
      </section>
    </aside>
  </div>
</div>

<div id="selection-toolbar" class="selection-toolbar" hidden>
  <button type="button" data-command="highlight" data-highlight-type="important">重要知识</button>
  <button type="button" data-command="highlight" data-highlight-type="method">方法技巧</button>
  <button type="button" data-command="highlight" data-highlight-type="inspiration">灵感启发</button>
  <button type="button" data-command="highlight" data-highlight-type="doubt">存疑风险</button>
  <span class="toolbar-divider"></span>
  <button type="button" data-command="comment">批注</button>
  <button type="button" data-command="question">提问</button>
  <button type="button" data-command="action">行动</button>
</div>

<div id="annotation-editor" class="annotation-editor" hidden aria-modal="true" role="dialog">
  <div class="editor-card">
    <header>
      <h2>个人批注</h2>
      <button type="button" data-editor-action="close" aria-label="关闭">×</button>
    </header>
    <label class="field-label">引用原文</label>
    <blockquote id="editorQuote"></blockquote>
    <label class="field-label" for="editorComment">我的思考</label>
    <textarea id="editorComment" rows="6"></textarea>
    <div class="editor-grid">
      <label>类型
        <select id="editorAnnotationType">
          <option value="insight">灵感</option>
          <option value="question">问题</option>
          <option value="association">联想</option>
          <option value="action">行动</option>
          <option value="doubt">存疑</option>
          <option value="highlight">高亮</option>
        </select>
      </label>
      <label>高亮语义
        <select id="editorHighlightType">
          <option value="important">重要知识</option>
          <option value="method">方法技巧</option>
          <option value="inspiration">灵感启发</option>
          <option value="doubt">存疑风险</option>
        </select>
      </label>
    </div>
    <label class="checkbox-row">
      <input id="editorIncludeAi" type="checkbox" checked>
      <span>允许进入 AI 二次分析</span>
    </label>
    <footer>
      <button type="button" class="danger-button" data-editor-action="delete">删除</button>
      <span></span>
      <button type="button" data-editor-action="cancel">取消</button>
      <button type="button" class="primary-button" data-editor-action="save">保存</button>
    </footer>
  </div>
</div>

<div id="toast" class="toast" hidden></div>

<script>
{reader_js}
</script>
<script>
{annotation_js}
</script>
<script>
{insight_js}
</script>
</body>
</html>"""


def generate_docx(data: Dict[str, Any], output_path: str | Path) -> str:
    try:
        from docx import Document
        from docx.shared import Pt
    except ImportError as exc:
        raise RuntimeError("生成 Word 需要安装 python-docx：pip install python-docx") from exc

    doc = Document()
    styles = doc.styles
    styles["Normal"].font.name = "Microsoft YaHei"
    styles["Normal"].font.size = Pt(10.5)

    content = data.get("content", {})
    analysis = data.get("analysis", {})
    title = content.get("title", "未命名AI资料")

    doc.add_heading(title, 0)
    p = doc.add_paragraph()
    p.add_run("分类：").bold = True
    p.add_run(analysis.get("category_path", "99_待整理/待确认"))
    p.add_run("\n标签：").bold = True
    p.add_run("、".join(analysis.get("tags", [])))

    sections = [
        ("一句话总结", content.get("summary", "暂未生成摘要。")),
        ("适用场景", bullet_list(infer_scenarios(data))),
        ("核心方法 / 操作步骤", ordered_list(content.get("key_points", []))),
        ("Prompt / 参数 / 配置", prompts_to_markdown(content.get("prompt_blocks", []), content.get("urls", []))),
        ("注意事项", bullet_list(build_notes(data))),
        ("资料判断", quality_to_markdown(analysis.get("quality", {}))),
        ("原始资料摘录", content.get("excerpt") or content.get("clean_text", "")[:1800]),
    ]
    for heading, text in sections:
        doc.add_heading(heading, level=1)
        for line in str(text).splitlines():
            if not line.strip() or line.strip().startswith("```"):
                continue
            doc.add_paragraph(line)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    return str(output_path)


def write_outputs(data: Dict[str, Any], out_dir: str | Path, formats: List[str], basename: str | None = None) -> Dict[str, str]:
    data = ensure_document_metadata(data)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    title = data.get("content", {}).get("title", "未命名AI资料")
    basename = basename or safe_filename(title)

    files = {}
    if "markdown" in formats or "md" in formats:
        path = out_dir / f"{basename}.md"
        path.write_text(generate_markdown(data), encoding="utf-8")
        files["markdown"] = str(path)
    if "html" in formats:
        path = out_dir / f"{basename}.html"
        path.write_text(generate_html(data), encoding="utf-8")
        files["html"] = str(path)
    if "docx" in formats or "word" in formats:
        path = out_dir / f"{basename}.docx"
        files["docx"] = generate_docx(data, path)
    if "json" in formats:
        path = out_dir / f"{basename}.json"
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        files["json"] = str(path)
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description="生成整理文档")
    parser.add_argument("data_json", help="classify_content.py 生成的数据 JSON")
    parser.add_argument("--out-dir", default="./output", help="输出目录")
    parser.add_argument("--formats", nargs="+", default=["markdown"], choices=["markdown", "html", "docx", "json", "md", "word"])
    args = parser.parse_args()

    data = json.loads(Path(args.data_json).read_text(encoding="utf-8"))
    files = write_outputs(data, args.out_dir, args.formats)
    print(json.dumps({"files": files}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
