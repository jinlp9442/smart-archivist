#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI 干货内容分类、标签、摘要和质量判断。"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
TOOL_ALIAS_PATH = ROOT_DIR / "references" / "tool_aliases.json"
FILTER_RULE_PATH = ROOT_DIR / "references" / "filter_rules.json"

CATEGORY_RULES = {
    "01_AI工具教程": {
        "keywords": ["安装", "登录", "设置", "配置", "入口", "打开", "使用方法", "教程", "步骤", "注册", "菜单"],
        "subcategories": ["ChatGPT", "Claude", "Gemini", "Kimi", "Midjourney", "Cursor", "其他工具"],
    },
    "02_Prompt提示词": {
        "keywords": ["prompt", "Prompt", "提示词", "咒语", "指令", "角色设定", "输出格式", "few-shot", "模板"],
        "subcategories": ["写作提示词", "产品经理提示词", "论文提示词", "绘图提示词", "代码提示词"],
    },
    "03_AI工作流": {
        "keywords": ["工作流", "自动化", "批量", "流程", "Agent", "RAG", "插件", "API", "MCP", "联动", "串联"],
        "subcategories": ["办公提效", "内容创作", "数据分析", "简历求职", "学习研究"],
    },
    "04_AI资源合集": {
        "keywords": ["合集", "清单", "导航", "大全", "资源", "免费", "白嫖", "优惠", "插件", "网站"],
        "subcategories": ["免费工具", "网站导航", "插件扩展", "模型资源"],
    },
    "05_AI案例灵感": {
        "keywords": ["案例", "作品", "效果", "展示", "拆解", "灵感", "应用场景", "爆款", "商业化"],
        "subcategories": ["产品案例", "商业案例", "设计案例", "爆款案例"],
    },
}

SCENE_KEYWORDS = {
    "#论文": ["论文", "文献", "摘要", "学术", "研究", "开题"],
    "#简历": ["简历", "求职", "面试", "BOSS", "秋招", "实习"],
    "#PPT": ["PPT", "幻灯片", "路演", "汇报", "演示"],
    "#编程": ["代码", "debug", "Python", "JavaScript", "前端", "程序"],
    "#数据分析": ["数据分析", "数据清洗", "Excel", "SQL", "Stata", "可视化", "统计分析"],
    "#产品经理": ["产品经理", "PRD", "原型", "需求", "用户故事", "流程图"],
    "#绘图": ["绘图", "图片", "生图", "海报", "设计", "Midjourney", "Stable Diffusion"],
    "#写作": ["写作", "文案", "文章", "标题", "改写", "润色"],
}

TYPE_TAGS = {
    "#教程": ["教程", "步骤", "使用方法", "安装", "配置"],
    "#Prompt": ["Prompt", "prompt", "提示词", "咒语", "指令"],
    "#案例": ["案例", "作品", "效果", "展示"],
    "#工具清单": ["清单", "合集", "导航", "工具", "网站"],
    "#避坑": ["避坑", "踩雷", "注意", "问题", "报错"],
}

SOCIAL_NOISE_FOR_TITLE = [
    "宝子们", "家人们", "姐妹们", "朋友们", "真的绝了", "太强了", "赶紧码住", "先收藏再说",
    "码住", "收藏", "关注我", "主页更多", "全文干货", "废话不多说"
]


def clean_title_candidate(title: str) -> str:
    for phrase in SOCIAL_NOISE_FOR_TITLE:
        title = title.replace(phrase, "")
    title = re.sub(r"^[，,！!。；;：:、\s]+|[，,！!。；;：:、\s]+$", "", title)
    title = re.sub(r"[，,！!。；;：:、]{2,}", "，", title)
    prev = None
    while prev != title:
        prev = title
        title = re.sub(r"^(今天|分享一个|分享一下|分享|这个|一篇)", "", title).strip()
    return title or "未命名AI资料"


def load_json(path: Path, default: Any) -> Any:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return default


def detect_tools(text: str) -> List[str]:
    aliases = load_json(TOOL_ALIAS_PATH, {})
    detected = []
    lower = text.lower()
    for canonical, names in aliases.items():
        for name in names:
            if name.lower() in lower:
                detected.append(canonical)
                break
    return detected


def score_category(text: str) -> Tuple[str, float]:
    scores = {}
    lower = text.lower()
    for category, rule in CATEGORY_RULES.items():
        score = 0
        for keyword in rule["keywords"]:
            if keyword.lower() in lower:
                score += 1
        scores[category] = score
    best = max(scores, key=scores.get)
    best_score = scores[best]
    if best_score == 0:
        return "99_待整理", 0.3
    total = sum(scores.values()) or 1
    confidence = min(0.45 + best_score / max(total, best_score + 1), 0.95)
    return best, round(confidence, 2)


def choose_subcategory(category: str, text: str, tools: List[str]) -> str:
    if category == "01_AI工具教程":
        for tool in tools:
            if tool in CATEGORY_RULES[category]["subcategories"]:
                return tool
        return "其他工具"
    if category == "02_Prompt提示词":
        if any(k in text for k in ["产品", "PRD", "需求", "产品经理"]):
            return "产品经理提示词"
        if any(k in text for k in ["论文", "学术", "文献", "开题"]):
            return "论文提示词"
        if any(k in text for k in ["画图", "绘图", "生图", "海报", "Midjourney"]):
            return "绘图提示词"
        if any(k in text for k in ["代码", "debug", "编程"]):
            return "代码提示词"
        return "写作提示词"
    if category == "03_AI工作流":
        if any(k in text for k in ["Excel", "PPT", "办公", "文档", "会议"]):
            return "办公提效"
        if any(k in text for k in ["数据", "SQL", "Stata", "分析"]):
            return "数据分析"
        if any(k in text for k in ["简历", "面试", "求职", "秋招"]):
            return "简历求职"
        if any(k in text for k in ["学习", "课程", "论文", "研究"]):
            return "学习研究"
        return "内容创作"
    if category == "04_AI资源合集":
        if any(k in text for k in ["免费", "白嫖", "优惠", "额度"]):
            return "免费工具"
        if any(k in text for k in ["网站", "导航", "网址", "链接"]):
            return "网站导航"
        if "插件" in text:
            return "插件扩展"
        return "模型资源" if "模型" in text else "网站导航"
    if category == "05_AI案例灵感":
        if "产品" in text:
            return "产品案例"
        if any(k in text for k in ["商业", "变现", "增长"]):
            return "商业案例"
        if any(k in text for k in ["设计", "海报", "视觉"]):
            return "设计案例"
        return "爆款案例"
    return "待确认"


def extract_title(text: str, tools: List[str], max_len: int = 48) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in lines[:12]:
        clean = re.sub(r"^[#*\-\d\.、\s]+", "", line).strip()
        clean = clean_title_candidate(clean)
        if 6 <= len(clean) <= max_len and not clean.startswith(("http", "www")):
            return clean[:max_len]
    if tools:
        return f"{tools[0]}资料整理"
    compact = re.sub(r"\s+", " ", text).strip()
    return (compact[:max_len] or "未命名AI资料")


def split_sentences(text: str) -> List[str]:
    parts = re.split(r"[。！？!?\n]+", text)
    return [p.strip() for p in parts if len(p.strip()) >= 8]


def generate_summary(text: str, category: str, tools: List[str]) -> str:
    tool_part = f"围绕{', '.join(tools[:3])}" if tools else "围绕 AI 工具或方法"
    category_part = category.split("_", 1)[-1] if "_" in category else category
    sentences = split_sentences(text)
    if sentences:
        core = sentences[0][:120]
        return f"这份资料主要{tool_part}，属于{category_part}类内容，核心信息是：{core}。"
    return f"这份资料主要{tool_part}，属于{category_part}类内容，适合进一步核对后归档。"


def extract_key_points(text: str) -> List[str]:
    points = []
    patterns = [
        r"^\s*[-*•]\s+(.+)$",
        r"^\s*\d+[\.、)]\s*(.+)$",
        r"^\s*[一二三四五六七八九十]+[、.]\s*(.+)$",
        r"^\s*第[一二三四五六七八九十0-9]+步[：:]?\s*(.+)$",
    ]
    for line in text.splitlines():
        stripped = line.strip()
        for pattern in patterns:
            m = re.match(pattern, stripped)
            if m:
                p = m.group(1).strip()
                if 6 <= len(p) <= 160:
                    points.append(p)
                break
    if len(points) < 3:
        for sent in split_sentences(text):
            if any(k in sent for k in ["步骤", "打开", "输入", "选择", "设置", "复制", "生成", "注意", "建议", "适合"]):
                points.append(sent[:160])
            if len(points) >= 8:
                break
    # 去重
    unique = []
    seen = set()
    for p in points:
        key = re.sub(r"\s+", "", p)
        if key not in seen:
            unique.append(p)
            seen.add(key)
    return unique[:10]


def extract_prompt_blocks(text: str) -> List[str]:
    blocks = []
    fenced = re.findall(r"```(?:text|prompt|markdown)?\s*\n(.*?)```", text, flags=re.S | re.I)
    blocks.extend([b.strip() for b in fenced if b.strip()])
    # 捕捉常见 Prompt 段落
    for m in re.finditer(r"(你是.{10,300}?)(?:\n\n|$)", text, flags=re.S):
        candidate = m.group(1).strip()
        if "请" in candidate or "输出" in candidate or "要求" in candidate:
            blocks.append(candidate)
    return list(dict.fromkeys(blocks))[:5]


def extract_urls(text: str) -> List[str]:
    return list(dict.fromkeys(re.findall(r"https?://[^\s)）>]+", text)))[:10]


def build_tags(text: str, tools: List[str], category: str, subcategory: str) -> List[str]:
    tags = []
    tags.extend(f"#{tool.replace(' ', '')}" for tool in tools[:4])
    for tag, keywords in TYPE_TAGS.items():
        if any(k.lower() in text.lower() for k in keywords):
            tags.append(tag)
    for tag, keywords in SCENE_KEYWORDS.items():
        if any(k.lower() in text.lower() for k in keywords):
            tags.append(tag)
    if category == "99_待整理":
        tags.append("#待确认")
    tags.append("#待验证")
    rules = load_json(FILTER_RULE_PATH, {})
    if any(k in text for k in rules.get("time_sensitive_keywords", [])):
        tags.append("#可能过期")
    # 去重保序
    return list(dict.fromkeys(tags))[:8]


def quality_judgement(text: str, points: List[str], prompt_blocks: List[str], urls: List[str]) -> Dict[str, str]:
    has_tool = bool(detect_tools(text))
    has_steps = len(points) >= 3 or any(k in text for k in ["第一步", "步骤", "打开", "设置", "输入"])
    has_prompt = bool(prompt_blocks) or "prompt" in text.lower() or "提示词" in text
    has_params = any(k in text for k in ["参数", "配置", "命令", "路径", "API", "版本"])

    value_score = sum([has_tool, has_steps, has_prompt, has_params, bool(urls)])
    action_score = sum([has_steps, has_prompt, has_params])
    risk_keywords = load_json(FILTER_RULE_PATH, {}).get("time_sensitive_keywords", [])
    risk_score = sum(1 for k in risk_keywords if k in text)

    value = "高" if value_score >= 3 else "中" if value_score >= 1 else "低"
    action = "高" if action_score >= 2 else "中" if action_score == 1 else "低"
    risk = "高" if risk_score >= 2 else "中" if risk_score == 1 else "低"
    advice = "建议收藏" if value == "高" and action != "低" and risk != "高" else "待验证后收藏" if value != "低" else "不建议收藏"
    return {"资料价值": value, "可操作性": action, "时效风险": risk, "收藏建议": advice}


def classify_text(text: str, source_metadata: Dict[str, Any] | None = None, clean_stats: Dict[str, Any] | None = None) -> Dict[str, Any]:
    source_metadata = source_metadata or {}
    clean_stats = clean_stats or {}
    tools = detect_tools(text)
    category, confidence = score_category(text)
    subcategory = choose_subcategory(category, text, tools)
    title = extract_title(text, tools)
    points = extract_key_points(text)
    prompts = extract_prompt_blocks(text)
    urls = extract_urls(text)
    tags = build_tags(text, tools, category, subcategory)
    quality = quality_judgement(text, points, prompts, urls)

    return {
        "metadata": {
            "processed_at": datetime.now().isoformat(timespec="seconds"),
            "source": source_metadata,
            "word_count": len(text),
            "clean_stats": clean_stats,
            "status": "待验证",
        },
        "analysis": {
            "category": category,
            "subcategory": subcategory,
            "category_path": f"{category}/{subcategory}" if subcategory else category,
            "confidence": confidence,
            "tools": tools,
            "tags": tags,
            "quality": quality,
        },
        "content": {
            "title": title,
            "summary": generate_summary(text, category, tools),
            "key_points": points,
            "prompt_blocks": prompts,
            "urls": urls,
            "clean_text": text,
            "excerpt": text[:1800],
        },
        "recommendations": {
            "needs_confirmation": confidence < 0.5 or len(text) < 80,
            "suggested_formats": ["markdown", "html"] if confidence >= 0.5 else ["markdown"],
        },
    }


def load_input(path: str) -> Tuple[str, Dict[str, Any], Dict[str, Any]]:
    raw = Path(path).read_text(encoding="utf-8")
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError:
        return raw, {}, {}

    if "clean_text" in obj:
        return obj["clean_text"], obj.get("metadata", {}), obj
    if "text" in obj:
        return obj["text"], obj.get("metadata", {}), {}
    if "content" in obj and "clean_text" in obj["content"]:
        return obj["content"]["clean_text"], obj.get("metadata", {}).get("source", {}), obj.get("metadata", {}).get("clean_stats", {})
    return raw, {}, {}


def main() -> None:
    parser = argparse.ArgumentParser(description="分类 AI 干货资料")
    parser.add_argument("input", help="clean_content.py 输出的 JSON，或纯文本文件")
    args = parser.parse_args()
    text, meta, clean_stats = load_input(args.input)
    print(json.dumps(classify_text(text, meta, clean_stats), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
