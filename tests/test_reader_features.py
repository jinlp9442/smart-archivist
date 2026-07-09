import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from annotation_ai_context import build_mode_payload, merge_annotations, validate_annotations_export
from classify_content import classify_text
from generate_document import generate_html, generate_markdown, write_outputs
from run_pipeline import run_pipeline


def sample_document():
    text = (
        "ChatGPT Agent 稳定性不只来自 Prompt。\n"
        "第一步：用 Tool Schema 约束可调用能力。\n"
        "第二步：用 Workflow 固定关键路径。\n"
        "第三步：对异常分支保留人工确认。"
    )
    source = {"source_type": "text", "source_path": "tests/sample_ai_note.txt"}
    return classify_text(text, source, {"removed_line_count": 0})


class ReaderHtmlTests(unittest.TestCase):
    def test_html_reader_has_stable_doc_id_and_annotatable_blocks(self):
        data = sample_document()
        html_a = generate_html(data)
        html_b = generate_html(data)

        doc_ids = re.findall(r'data-doc-id="([^"]+)"', html_a)
        self.assertEqual(len(doc_ids), 1)
        self.assertTrue(doc_ids[0].startswith("doc_"))
        self.assertIn(f'data-doc-id="{doc_ids[0]}"', html_b)

        block_ids = re.findall(r'data-block-id="(block_\d+)"', html_a)
        self.assertGreaterEqual(len(block_ids), 6)
        self.assertEqual(len(block_ids), len(set(block_ids)))
        self.assertIn('id="insight-panel"', html_a)
        self.assertIn('id="selection-toolbar"', html_a)
        self.assertIn("smart_archivist_annotations:", html_a)
        self.assertIn("chooseMatchWithContext", html_a)

    def test_write_outputs_keeps_existing_formats_and_json_metadata(self):
        data = sample_document()
        markdown = generate_markdown(data)
        self.assertIn("## 一句话总结", markdown)
        self.assertIn("## 原始资料摘录", markdown)

        with tempfile.TemporaryDirectory() as tmp:
            files = write_outputs(data, tmp, ["markdown", "html", "json"], basename="sample")
            self.assertTrue(Path(files["markdown"]).exists())
            self.assertTrue(Path(files["html"]).exists())
            metadata = json.loads(Path(files["json"]).read_text(encoding="utf-8"))["metadata"]
            self.assertTrue(metadata["doc_id"].startswith("doc_"))
            self.assertEqual(metadata["doc_version"], "v1")
            self.assertEqual(metadata["reading_status"], "unread")


class AnnotationAiContextTests(unittest.TestCase):
    def test_ai_context_filters_annotations_and_keeps_prompt_contract(self):
        document = {
            "doc_id": "doc_demo",
            "title": "Agent 稳定性",
            "summary": "讨论 Prompt、Workflow 与 Tool Schema 的边界。",
        }
        annotations = {
            "schema_version": "1.0",
            "doc_id": "doc_demo",
            "annotations": [
                {
                    "annotation_id": "ann_001",
                    "doc_id": "doc_demo",
                    "anchor_type": "text",
                    "block_id": "block_001",
                    "selected_text": "Prompt 不足以保障稳定性",
                    "annotation_type": "doubt",
                    "highlight_type": "doubt",
                    "comment": "这里需要和审批 Agent 的异常处理关联。",
                    "include_in_ai_context": True,
                },
                {
                    "annotation_id": "ann_002",
                    "doc_id": "doc_demo",
                    "selected_text": "不进入上下文",
                    "include_in_ai_context": False,
                },
            ],
        }
        payload = build_mode_payload(document, annotations, "ask_my_notes", "我对稳定性有哪些看法？")
        self.assertEqual(len(payload["context"]["annotations"]), 1)
        self.assertEqual(payload["context"]["annotations"][0]["annotation_id"], "ann_001")
        self.assertIn("来源：ann_xxx", payload["messages"][1]["content"])
        self.assertIn("不要使用外部常识", payload["messages"][0]["content"])

    def test_annotation_import_validation_and_merge_dedupe(self):
        payload = {
            "schema_version": "1.0",
            "doc_id": "doc_a",
            "annotations": [{"annotation_id": "ann_001"}],
        }
        validate_annotations_export(payload, expected_doc_id="doc_a")
        with self.assertRaises(ValueError):
            validate_annotations_export(payload, expected_doc_id="doc_b")

        merged, stats = merge_annotations(
            [{"annotation_id": "ann_001", "comment": "old"}],
            [{"annotation_id": "ann_001", "comment": "new"}, {"annotation_id": "ann_002"}],
        )
        self.assertEqual([item["annotation_id"] for item in merged], ["ann_001", "ann_002"])
        self.assertEqual(stats["skipped"], 1)


class PipelineRegressionTests(unittest.TestCase):
    def test_pipeline_generates_markdown_html_json_and_index(self):
        sample = ROOT / "tests" / "sample_ai_note.txt"
        with tempfile.TemporaryDirectory() as tmp:
            result = run_pipeline(str(sample), base_path=tmp, formats=["markdown", "html"], no_backup=True)
            files = result["archive"]["files"]
            self.assertTrue(Path(files["markdown"]).exists())
            self.assertTrue(Path(files["html"]).exists())
            self.assertTrue(Path(files["json"]).exists())
            self.assertTrue(Path(result["archive"]["index"]).exists())
            html = Path(files["html"]).read_text(encoding="utf-8")
            self.assertIn('id="reader-article"', html)
            self.assertIn('data-block-id="block_001"', html)


if __name__ == "__main__":
    unittest.main()
