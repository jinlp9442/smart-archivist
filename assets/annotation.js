(function () {
  "use strict";

  const HIGHLIGHT_LABELS = {
    important: "重要知识",
    method: "方法技巧",
    inspiration: "灵感启发",
    doubt: "存疑风险"
  };

  const TYPE_LABELS = {
    highlight: "高亮",
    insight: "灵感",
    question: "问题",
    association: "联想",
    action: "行动",
    doubt: "存疑"
  };

  const CONTEXT_CHARS = 32;
  const api = {};
  let article = null;
  let docId = "";
  let docVersion = "v1";
  let storageKey = "";
  let state = null;
  let currentSelection = null;
  let pendingDraft = null;
  let activeAnnotationId = null;

  function nowIso() {
    return new Date().toISOString();
  }

  function newAnnotationId() {
    return "ann_" + Date.now().toString(36) + "_" + Math.random().toString(36).slice(2, 7);
  }

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function getBlock(blockId) {
    if (!article || !blockId) return null;
    return article.querySelector('[data-block-id="' + CSS.escape(blockId) + '"]');
  }

  function getSourceText(block) {
    if (!block) return "";
    if (typeof block.__sourceText !== "string") {
      block.__sourceText = block.textContent || "";
    }
    return block.__sourceText;
  }

  function initBlockSources() {
    article.querySelectorAll(".annotatable-block").forEach(function (block) {
      getSourceText(block);
    });
  }

  function baseStore() {
    return {
      schema_version: "1.0",
      doc_id: docId,
      doc_version: docVersion,
      reading_status: "unread",
      annotations: [],
      ai_results: {},
      updated_at: nowIso()
    };
  }

  function loadStore() {
    const fallback = baseStore();
    const raw = localStorage.getItem(storageKey);
    if (!raw) return fallback;
    try {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) {
        fallback.annotations = parsed;
        return fallback;
      }
      return Object.assign(fallback, parsed, {
        annotations: Array.isArray(parsed.annotations) ? parsed.annotations : []
      });
    } catch (error) {
      console.warn("annotation store parse failed", error);
      return fallback;
    }
  }

  function saveStore() {
    if (!state) return;
    state.updated_at = nowIso();
    localStorage.setItem(storageKey, JSON.stringify(state));
    dispatchUpdate();
  }

  function dispatchUpdate() {
    document.dispatchEvent(new CustomEvent("smartarchivist:annotations-updated", {
      detail: {
        doc_id: docId,
        annotations: api.getAnnotations(),
        store: api.getStore()
      }
    }));
  }

  function recomputeReadingStatus(forceStatus) {
    if (forceStatus) {
      state.reading_status = forceStatus;
    } else if (state.reading_status === "distilled") {
      state.reading_status = "distilled";
    } else {
      const valid = state.annotations.filter(function (ann) { return !ann.orphaned; });
      const hasPersonalComment = valid.some(function (ann) {
        return String(ann.comment || "").trim() || !["highlight", ""].includes(ann.annotation_type || "");
      });
      state.reading_status = hasPersonalComment ? "annotated" : valid.length ? "reading" : "unread";
    }
    if (window.SmartArchivist && window.SmartArchivist.setReadingStatus) {
      window.SmartArchivist.setReadingStatus(state.reading_status);
    }
  }

  function findOccurrences(source, needle) {
    const positions = [];
    if (!needle) return positions;
    let index = source.indexOf(needle);
    while (index !== -1) {
      positions.push(index);
      index = source.indexOf(needle, index + Math.max(needle.length, 1));
    }
    return positions;
  }

  function chooseMatchWithContext(source, ann) {
    const text = ann.selected_text || "";
    const positions = findOccurrences(source, text);
    if (!positions.length) return null;
    if (positions.length === 1) return { start: positions[0], end: positions[0] + text.length };

    const prefix = String(ann.prefix || "");
    const suffix = String(ann.suffix || "");
    let best = positions[0];
    let bestScore = -1;
    positions.forEach(function (pos) {
      const before = source.slice(Math.max(0, pos - Math.max(prefix.length, CONTEXT_CHARS)), pos);
      const after = source.slice(pos + text.length, pos + text.length + Math.max(suffix.length, CONTEXT_CHARS));
      let score = 0;
      if (prefix && before.endsWith(prefix.slice(-Math.min(prefix.length, CONTEXT_CHARS)))) score += 2;
      if (suffix && after.startsWith(suffix.slice(0, Math.min(suffix.length, CONTEXT_CHARS)))) score += 2;
      if (score > bestScore) {
        bestScore = score;
        best = pos;
      }
    });
    return { start: best, end: best + text.length };
  }

  function relocateAnnotation(ann) {
    if (!ann || ann.anchor_type === "block") {
      const block = getBlock(ann.block_id);
      ann.orphaned = !block;
      return !ann.orphaned;
    }

    let block = getBlock(ann.block_id);
    if (block) {
      const source = getSourceText(block);
      const start = Number(ann.start_offset);
      const end = Number(ann.end_offset);
      if (Number.isFinite(start) && Number.isFinite(end) && source.slice(start, end) === ann.selected_text) {
        ann.orphaned = false;
        return true;
      }
      const sameBlockMatch = chooseMatchWithContext(source, ann);
      if (sameBlockMatch) {
        ann.start_offset = sameBlockMatch.start;
        ann.end_offset = sameBlockMatch.end;
        ann.orphaned = false;
        return true;
      }
    }

    const blocks = Array.from(article.querySelectorAll(".annotatable-block"));
    for (const candidate of blocks) {
      const match = chooseMatchWithContext(getSourceText(candidate), ann);
      if (match) {
        ann.block_id = candidate.dataset.blockId;
        ann.start_offset = match.start;
        ann.end_offset = match.end;
        ann.orphaned = false;
        return true;
      }
    }

    ann.orphaned = true;
    return false;
  }

  function relocateAllAnnotations() {
    let changed = false;
    state.annotations.forEach(function (ann) {
      const before = JSON.stringify({
        block_id: ann.block_id,
        start_offset: ann.start_offset,
        end_offset: ann.end_offset,
        orphaned: ann.orphaned
      });
      relocateAnnotation(ann);
      const after = JSON.stringify({
        block_id: ann.block_id,
        start_offset: ann.start_offset,
        end_offset: ann.end_offset,
        orphaned: ann.orphaned
      });
      if (before !== after) changed = true;
    });
    if (changed) saveStore();
  }

  function ensureBlockButton(block) {
    if (block.querySelector(".block-think-button")) return;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "block-think-button";
    button.textContent = "添加思考";
    button.addEventListener("click", function (event) {
      event.preventDefault();
      event.stopPropagation();
      openEditorForBlock(block);
    });
    block.appendChild(button);
  }

  function renderBlock(block, annotations) {
    const source = getSourceText(block);
    const textAnnotations = annotations
      .filter(function (ann) {
        return ann.anchor_type === "text" && !ann.orphaned && ann.block_id === block.dataset.blockId;
      })
      .sort(function (a, b) { return Number(a.start_offset) - Number(b.start_offset); });

    let cursor = 0;
    let rendered = "";
    textAnnotations.forEach(function (ann) {
      const start = Number(ann.start_offset);
      const end = Number(ann.end_offset);
      if (!Number.isFinite(start) || !Number.isFinite(end) || start < cursor || end <= start || end > source.length) {
        return;
      }
      rendered += escapeHtml(source.slice(cursor, start));
      const highlightType = ann.highlight_type || "important";
      const activeClass = ann.annotation_id === activeAnnotationId ? " active" : "";
      rendered += '<span class="highlight-span highlight-' + escapeHtml(highlightType) + activeClass +
        '" data-annotation-id="' + escapeHtml(ann.annotation_id) +
        '" title="' + escapeHtml(HIGHLIGHT_LABELS[highlightType] || "高亮") + '">' +
        escapeHtml(source.slice(start, end)) + "</span>";
      cursor = end;
    });
    rendered += escapeHtml(source.slice(cursor));
    block.innerHTML = rendered;

    const hasBlockAnnotation = annotations.some(function (ann) {
      return ann.anchor_type === "block" && !ann.orphaned && ann.block_id === block.dataset.blockId;
    });
    block.classList.toggle("has-block-annotation", hasBlockAnnotation);
    ensureBlockButton(block);
  }

  function renderHighlights() {
    const annotations = api.getAnnotations();
    article.querySelectorAll(".annotatable-block").forEach(function (block) {
      renderBlock(block, annotations);
    });
  }

  function elementFromNode(node) {
    if (!node) return null;
    return node.nodeType === Node.ELEMENT_NODE ? node : node.parentElement;
  }

  function blockFromNode(node) {
    const element = elementFromNode(node);
    return element ? element.closest(".annotatable-block") : null;
  }

  function selectionIsInsideReader(selection) {
    if (!selection || selection.rangeCount === 0 || selection.isCollapsed) return false;
    const range = selection.getRangeAt(0);
    const common = elementFromNode(range.commonAncestorContainer);
    if (!common || !article.contains(common)) return false;
    if (common.closest(".selection-toolbar, .annotation-editor, .insight-panel, .sidebar, button")) return false;
    return true;
  }

  function computeOffsets(block, range) {
    const preRange = document.createRange();
    preRange.selectNodeContents(block);
    preRange.setEnd(range.startContainer, range.startOffset);
    const start = preRange.toString().length;
    const selected = range.toString();
    const leading = (selected.match(/^\s*/) || [""])[0].length;
    const trailing = (selected.match(/\s*$/) || [""])[0].length;
    return {
      start: start + leading,
      end: start + selected.length - trailing,
      text: selected.trim()
    };
  }

  function captureSelection() {
    const selection = window.getSelection();
    if (!selectionIsInsideReader(selection)) {
      hideToolbar();
      return;
    }
    const range = selection.getRangeAt(0);
    const startBlock = blockFromNode(range.startContainer);
    const endBlock = blockFromNode(range.endContainer);
    if (!startBlock || !endBlock) {
      hideToolbar();
      return;
    }
    if (startBlock !== endBlock) {
      hideToolbar();
      window.SmartArchivist.toast("暂不支持跨多个内容块创建批注，请缩小选择范围。", "warn");
      return;
    }
    const offsets = computeOffsets(startBlock, range);
    if (!offsets.text) {
      hideToolbar();
      return;
    }
    currentSelection = {
      block: startBlock,
      block_id: startBlock.dataset.blockId,
      start_offset: offsets.start,
      end_offset: offsets.end,
      selected_text: offsets.text
    };
    showToolbar(range.getBoundingClientRect());
  }

  function showToolbar(rect) {
    const toolbar = document.getElementById("selection-toolbar");
    if (!toolbar || !rect) return;
    toolbar.hidden = false;
    const width = toolbar.offsetWidth || 420;
    const left = Math.min(Math.max(rect.left + rect.width / 2 - width / 2, 8), window.innerWidth - width - 8);
    const above = rect.top - 52;
    toolbar.style.left = left + "px";
    toolbar.style.top = (above > 8 ? above : rect.bottom + 10) + "px";
  }

  function hideToolbar() {
    const toolbar = document.getElementById("selection-toolbar");
    if (toolbar) toolbar.hidden = true;
  }

  function buildSelectionDraft(annotationType, highlightType, comment) {
    if (!currentSelection) return null;
    const block = currentSelection.block;
    const source = getSourceText(block);
    return {
      annotation_id: newAnnotationId(),
      doc_id: docId,
      doc_version: docVersion,
      anchor_type: "text",
      block_id: currentSelection.block_id,
      start_offset: currentSelection.start_offset,
      end_offset: currentSelection.end_offset,
      selected_text: currentSelection.selected_text,
      prefix: source.slice(Math.max(0, currentSelection.start_offset - CONTEXT_CHARS), currentSelection.start_offset),
      suffix: source.slice(currentSelection.end_offset, currentSelection.end_offset + CONTEXT_CHARS),
      annotation_type: annotationType || "highlight",
      highlight_type: highlightType || "important",
      comment: comment || "",
      include_in_ai_context: true,
      created_at: nowIso(),
      updated_at: nowIso(),
      orphaned: false
    };
  }

  function buildBlockDraft(block) {
    const source = getSourceText(block);
    return {
      annotation_id: newAnnotationId(),
      doc_id: docId,
      doc_version: docVersion,
      anchor_type: "block",
      block_id: block.dataset.blockId,
      start_offset: null,
      end_offset: null,
      selected_text: source.slice(0, 220),
      prefix: "",
      suffix: "",
      annotation_type: "insight",
      highlight_type: "inspiration",
      comment: "",
      include_in_ai_context: true,
      created_at: nowIso(),
      updated_at: nowIso(),
      orphaned: false
    };
  }

  function upsertAnnotation(annotation) {
    const index = state.annotations.findIndex(function (ann) {
      return ann.annotation_id === annotation.annotation_id;
    });
    if (index >= 0) state.annotations[index] = annotation;
    else state.annotations.push(annotation);
    relocateAnnotation(annotation);
    recomputeReadingStatus();
    saveStore();
    renderHighlights();
  }

  function createHighlight(highlightType) {
    const draft = buildSelectionDraft("highlight", highlightType, "");
    if (!draft) {
      window.SmartArchivist.toast("请先选择正文内容。", "warn");
      return;
    }
    upsertAnnotation(draft);
    window.getSelection().removeAllRanges();
    hideToolbar();
  }

  function openEditorWithDraft(draft, isExisting) {
    const editor = document.getElementById("annotation-editor");
    if (!editor || !draft) return;
    pendingDraft = Object.assign({}, draft);
    editor.dataset.editingId = isExisting ? draft.annotation_id : "";
    document.getElementById("editorQuote").textContent = draft.selected_text || "整段内容";
    document.getElementById("editorComment").value = draft.comment || "";
    document.getElementById("editorAnnotationType").value = draft.annotation_type || "insight";
    document.getElementById("editorHighlightType").value = draft.highlight_type || "important";
    document.getElementById("editorIncludeAi").checked = draft.include_in_ai_context !== false;
    const deleteButton = editor.querySelector('[data-editor-action="delete"]');
    if (deleteButton) deleteButton.hidden = !isExisting;
    editor.hidden = false;
  }

  function openEditorForSelection(annotationType, highlightType) {
    const draft = buildSelectionDraft(annotationType, highlightType, "");
    if (!draft) {
      window.SmartArchivist.toast("请先选择正文内容。", "warn");
      return;
    }
    openEditorWithDraft(draft, false);
    hideToolbar();
  }

  function openEditorForBlock(block) {
    openEditorWithDraft(buildBlockDraft(block), false);
  }

  function closeEditor() {
    const editor = document.getElementById("annotation-editor");
    if (editor) editor.hidden = true;
    pendingDraft = null;
  }

  function saveEditor() {
    const editor = document.getElementById("annotation-editor");
    if (!editor || !pendingDraft) return;
    const editingId = editor.dataset.editingId;
    const existing = editingId ? state.annotations.find(function (ann) { return ann.annotation_id === editingId; }) : null;
    const base = existing ? Object.assign({}, existing) : Object.assign({}, pendingDraft);
    base.comment = document.getElementById("editorComment").value.trim();
    base.annotation_type = document.getElementById("editorAnnotationType").value;
    base.highlight_type = document.getElementById("editorHighlightType").value;
    base.include_in_ai_context = document.getElementById("editorIncludeAi").checked;
    base.updated_at = nowIso();
    if (!existing) base.created_at = base.created_at || nowIso();
    upsertAnnotation(base);
    closeEditor();
  }

  function deleteAnnotation(annotationId) {
    const before = state.annotations.length;
    state.annotations = state.annotations.filter(function (ann) {
      return ann.annotation_id !== annotationId;
    });
    if (before !== state.annotations.length) {
      recomputeReadingStatus();
      saveStore();
      renderHighlights();
    }
  }

  function bindToolbar() {
    const toolbar = document.getElementById("selection-toolbar");
    if (!toolbar) return;
    toolbar.addEventListener("click", function (event) {
      const button = event.target.closest("button[data-command]");
      if (!button) return;
      const command = button.dataset.command;
      if (command === "highlight") createHighlight(button.dataset.highlightType || "important");
      if (command === "comment") openEditorForSelection("insight", "inspiration");
      if (command === "question") openEditorForSelection("question", "doubt");
      if (command === "action") openEditorForSelection("action", "method");
    });
  }

  function bindEditor() {
    const editor = document.getElementById("annotation-editor");
    if (!editor) return;
    editor.addEventListener("click", function (event) {
      if (event.target === editor) closeEditor();
      const button = event.target.closest("[data-editor-action]");
      if (!button) return;
      const action = button.dataset.editorAction;
      if (action === "close" || action === "cancel") closeEditor();
      if (action === "save") saveEditor();
      if (action === "delete" && editor.dataset.editingId) {
        deleteAnnotation(editor.dataset.editingId);
        closeEditor();
      }
    });
  }

  function bindSelection() {
    document.addEventListener("mouseup", function (event) {
      if (event.target.closest(".selection-toolbar, .annotation-editor, .insight-panel, .sidebar")) return;
      window.setTimeout(captureSelection, 0);
    });
    document.addEventListener("keyup", function () {
      window.setTimeout(captureSelection, 0);
    });
    document.addEventListener("mousedown", function (event) {
      if (!event.target.closest(".selection-toolbar") && !event.target.closest(".annotatable-block")) {
        hideToolbar();
      }
    });
    article.addEventListener("click", function (event) {
      const span = event.target.closest(".highlight-span[data-annotation-id]");
      if (!span) return;
      api.focusAnnotation(span.dataset.annotationId);
      document.dispatchEvent(new CustomEvent("smartarchivist:annotation-activated", {
        detail: { annotation_id: span.dataset.annotationId }
      }));
    });
  }

  function exportAnnotations() {
    const payload = {
      schema_version: "1.0",
      doc_id: docId,
      exported_at: nowIso(),
      annotations: api.getAnnotations()
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json;charset=utf-8" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "smart_archivist_annotations_" + docId + ".json";
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(function () { URL.revokeObjectURL(link.href); }, 1000);
  }

  function validateImportPayload(payload) {
    if (!payload || payload.schema_version !== "1.0" || !Array.isArray(payload.annotations)) {
      throw new Error("批注 JSON 缺少 schema_version 或 annotations。");
    }
    if (!payload.doc_id) throw new Error("批注 JSON 缺少 doc_id。");
    return true;
  }

  function importAnnotationsPayload(payload) {
    validateImportPayload(payload);
    if (payload.doc_id !== docId) {
      const allowed = window.confirm("导入文件的 doc_id 与当前文档不一致，是否仍然合并？");
      if (!allowed) return { imported: 0, skipped: payload.annotations.length };
    }
    const existing = new Set(state.annotations.map(function (ann) { return ann.annotation_id; }));
    let imported = 0;
    payload.annotations.forEach(function (ann) {
      if (!ann || !ann.annotation_id || existing.has(ann.annotation_id)) return;
      const normalized = Object.assign({}, ann, {
        doc_id: docId,
        doc_version: ann.doc_version || docVersion,
        updated_at: ann.updated_at || nowIso(),
        created_at: ann.created_at || nowIso()
      });
      state.annotations.push(normalized);
      existing.add(normalized.annotation_id);
      imported += 1;
    });
    relocateAllAnnotations();
    recomputeReadingStatus();
    saveStore();
    renderHighlights();
    return { imported: imported, skipped: payload.annotations.length - imported };
  }

  function importAnnotationsFile(file) {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = function () {
      try {
        const result = importAnnotationsPayload(JSON.parse(reader.result));
        window.SmartArchivist.toast("已导入 " + result.imported + " 条批注。", "info");
      } catch (error) {
        window.SmartArchivist.toast(error.message, "error");
      }
    };
    reader.readAsText(file, "utf-8");
  }

  function buildClientContext() {
    const data = window.SmartArchivist.getDocumentData ? window.SmartArchivist.getDocumentData() : {};
    return {
      schema_version: "1.0",
      doc_id: docId,
      doc_version: docVersion,
      document: data,
      annotations: api.getAnnotations().filter(function (ann) {
        return ann.include_in_ai_context !== false;
      })
    };
  }

  api.getLabels = function () {
    return { highlight: HIGHLIGHT_LABELS, type: TYPE_LABELS };
  };

  api.getAnnotations = function () {
    return state ? state.annotations.slice() : [];
  };

  api.getStore = function () {
    return state ? JSON.parse(JSON.stringify(state)) : baseStore();
  };

  api.openEditor = function (annotationId) {
    const ann = state.annotations.find(function (item) { return item.annotation_id === annotationId; });
    if (ann) openEditorWithDraft(ann, true);
  };

  api.deleteAnnotation = deleteAnnotation;
  api.exportAnnotations = exportAnnotations;
  api.importAnnotationsPayload = importAnnotationsPayload;
  api.buildClientContext = buildClientContext;

  api.focusAnnotation = function (annotationId) {
    activeAnnotationId = annotationId;
    const ann = state.annotations.find(function (item) { return item.annotation_id === annotationId; });
    renderHighlights();
    if (!ann) return;
    const block = getBlock(ann.block_id);
    if (block) {
      block.scrollIntoView({ behavior: "smooth", block: "center" });
      block.classList.add("active-block");
      window.setTimeout(function () { block.classList.remove("active-block"); }, 1200);
    }
  };

  api.markDistilled = function (mode, result) {
    state.ai_results = state.ai_results || {};
    state.ai_results[mode] = {
      result: result,
      updated_at: nowIso()
    };
    if (mode === "personal_summary") state.personal_summary = result;
    if (mode === "organize_notes") state.distilled_notes = result;
    recomputeReadingStatus("distilled");
    saveStore();
  };

  function bindImportExportShortcuts() {
    document.addEventListener("click", function (event) {
      const button = event.target.closest("[data-action]");
      if (!button) return;
      if (button.dataset.action === "export-annotations") exportAnnotations();
      if (button.dataset.action === "import-annotations") {
        const input = document.getElementById("annotationImportInput");
        if (input) input.click();
      }
    });
    const input = document.getElementById("annotationImportInput");
    if (input) {
      input.addEventListener("change", function () {
        importAnnotationsFile(input.files && input.files[0]);
        input.value = "";
      });
    }
  }

  function init() {
    article = document.getElementById("reader-article");
    if (!article) return;
    docId = article.dataset.docId;
    docVersion = article.dataset.docVersion || "v1";
    storageKey = "smart_archivist_annotations:" + docId;
    state = loadStore();
    initBlockSources();
    relocateAllAnnotations();
    renderHighlights();
    recomputeReadingStatus();
    bindToolbar();
    bindEditor();
    bindSelection();
    bindImportExportShortcuts();
    dispatchUpdate();
  }

  window.SmartArchivistAnnotations = api;
  document.addEventListener("DOMContentLoaded", init);
})();
