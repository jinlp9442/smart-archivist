# Changelog

## v2.0.0 - 2026-07-09

### Added
- 将 HTML 输出升级为单文件知识阅读器：左侧目录、正文阅读区、右侧“我的思考”面板、主题切换、移动端抽屉。
- 新增可批注正文 block，生成稳定 `doc_id`、`doc_version`、`reading_status` 与 `data-block-id`。
- 新增语义高亮：`important`、`method`、`inspiration`、`doubt`。
- 新增文本批注、段落级批注、批注编辑/删除/定位、localStorage 持久化、JSON 导入导出。
- 新增 stable anchor 恢复策略：`block_id` → `selected_text` → `prefix/suffix` → `orphaned`。
- 新增 `assets/reader.css`、`assets/reader.js`、`assets/annotation.js`、`assets/insight-panel.js`，HTML 生成时内联注入。
- 新增 `scripts/annotation_ai_context.py`、`scripts/reprocess_insights.py`、`scripts/reader_server.py`。
- 新增 P1 AI 二次加工模式：`organize_notes`、`personal_summary`、`ask_my_notes`。
- 新增 `tests/test_reader_features.py`、`tests/sample_document.json`、`tests/sample_annotations.json`。

### Changed
- `generate_document.py` 的 HTML 生成不再使用简单静态页面，改为阅读优先、批注轻量、AI 入口明确的 Reader Layout。
- JSON 输出会保留文档身份与阅读加工状态；Markdown 与 DOCX 原有生成路径保持兼容。
- README 与 SKILL 版本统一到 v2.0.0。

### Not Included
- 未实现登录、云同步、多人协作、知识图谱、向量数据库、跨文档 RAG、定期复习提醒、长期用户画像、复杂权限、图片坐标批注和 Canvas 手绘。

## v1.3.1 - 2026-05-07

- 新增输出格式确认规则：用户未说明保存格式时，必须先询问保存为 ① Markdown、② HTML、③ DOCX 中的哪一种或哪几种。
- `run_pipeline.py` 支持在未传入 `--formats` 时进行命令行交互式选择。
- `config.example.json` 将 `default_formats` 改为空列表，并新增 `format_selection_required` 与 `allowed_formats`。

# CHANGELOG

## v1.3 - 2026-05-07

### Changed
- 重写 SKILL.md，明确“AI 干货整理官”定位，去掉过度承诺。
- 分类体系从通用工作文档改为 AI 知识库目录。
- 默认交互从“三步确认”改为“先整理，后调整”。

### Added
- `scripts/run_pipeline.py` 主入口。
- `scripts/ingest_file.py` 多格式文本读取入口。
- `scripts/clean_content.py` 可配置清洗规则。
- `scripts/classify_content.py` 分类、标签、质量判断。
- `references/filter_rules.json`、`references/tool_aliases.json`、`references/prompt_templates.md`。
- `README.md` 和测试样例。

### Fixed
- 修复 Word 生成函数返回 Document 但被当成字符串写入的问题。
- 避免 AI 干货场景下误做人名识别。
- 归档脚本现在会真正生成文档文件，而不是只返回路径。
