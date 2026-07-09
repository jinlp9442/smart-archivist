# smart-archivist v2.0.0

AI 资料整理与个人知识加工 skill。v2.0.0 从“AI 资料整理工具”升级为 Human-in-the-loop 的 AI 知识加工闭环：AI 完成第一轮清洗和结构化，用户通过高亮与批注注入个人判断，AI 再根据个人思考完成二次归纳。

## 主链路

```text
输入资料
↓
提取
↓
清洗
↓
分类
↓
结构化文档
↓
阅读与高亮
↓
个人批注
↓
AI 二次加工
↓
个人知识沉淀
```

## 快速使用

```bash
cd smart-archivist
pip install -r scripts/requirements.txt
python scripts/run_pipeline.py tests/sample_ai_note.txt --base-path ./AI资料库 --formats markdown html docx
```

如果没有传入 `--formats`，脚本会询问保存格式，可多选：

```text
① Markdown  ② HTML  ③ DOCX
```

HTML 文件是单文件阅读器，CSS/JS 会在生成时内联，不依赖归档目录层级。

## HTML 阅读器

HTML 输出现在包含：

- 左侧目录：自动从 H2 生成，支持展开/收起、平滑滚动、当前区块高亮。
- 中间正文：每个可批注段落、列表项、Prompt block、代码/摘录块都有稳定 `data-block-id`。
- 右侧“我的思考”：批注列表、类型筛选、导入/导出、AI 二次加工入口。
- 语义高亮：`important`、`method`、`inspiration`、`doubt`，数据层保存语义值而不是颜色值。
- 本地持久化：默认使用 `localStorage`，key 为 `smart_archivist_annotations:{doc_id}`。
- 稳定锚点恢复：优先 `block_id`，再匹配 `selected_text`，再用 `prefix/suffix` 辅助，失败时标记为 orphaned 而不删除数据。

## AI 二次加工

前端不写入 API Key。需要 AI 能力时先启动本地服务，并通过环境变量配置 OpenAI-compatible Provider：

```bash
set AI_API_BASE=https://your-compatible-endpoint/v1
set AI_API_KEY=your-key
set AI_MODEL=your-model
python scripts/reader_server.py --host 127.0.0.1 --port 8765
```

HTML 右侧按钮会调用：

```text
POST /api/organize-notes
POST /api/personal-summary
POST /api/ask-my-notes
```

未配置 AI 服务时，高亮、批注、导入导出仍可离线使用；AI 按钮会显示明确错误，不会生成假结果。也可以先点击“生成 AI Context”，手动拿到用于模型调用的上下文。

CLI 入口：

```bash
python scripts/reprocess_insights.py \
  --document tests/sample_document.json \
  --annotations tests/sample_annotations.json \
  --mode personal_summary \
  --context-only
```

支持模式：

- `organize_notes`：整理我的思考。
- `personal_summary`：生成个人版总结，不覆盖原始 `summary`。
- `ask_my_notes`：仅基于个人批注回答，并引用 annotation ID。

## 脚本结构

```text
scripts/ingest_file.py              读取 txt/md/docx/xlsx/pdf/图片 OCR 文本
scripts/clean_content.py            清洗口水话、引流话术、重复内容
scripts/classify_content.py         分类、标签、摘要、质量判断
scripts/generate_document.py        生成 Markdown / HTML Reader / DOCX / JSON
scripts/organize_files.py           归档、备份原始文件、更新 README 索引
scripts/run_pipeline.py             一键完成全流程
scripts/annotation_ai_context.py    构建批注 AI Context 和 Prompt
scripts/reprocess_insights.py       批注驱动的 AI 二次加工 CLI
scripts/reader_server.py            HTML Reader 本地 AI API
```

前端资源：

```text
assets/reader.css
assets/reader.js
assets/annotation.js
assets/insight-panel.js
```

## 测试

```bash
python -m compileall scripts
node --check assets/reader.js
node --check assets/annotation.js
node --check assets/insight-panel.js
python -m unittest discover -s tests
python scripts/run_pipeline.py tests/sample_ai_note.txt --base-path ./AI资料库 --formats html
python scripts/run_pipeline.py tests/sample_ai_note.txt --base-path ./AI资料库_regression --formats markdown html docx
```

## 本期范围

已实现 P0 + P1：阅读器、文本/段落批注、语义高亮、本地持久化、JSON 导入导出、AI Context、个人版总结、整理我的思考、Ask My Notes、本地服务 API。

未实现 P2：用户登录、云同步、多人协作、跨用户共享、知识图谱、向量数据库、跨文档 RAG、定期复习提醒、长期用户画像、复杂权限系统、图片坐标批注、Canvas 手绘涂鸦。
