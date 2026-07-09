(function () {
  "use strict";

  const FILTERS = [
    ["all", "全部"],
    ["highlight", "高亮"],
    ["insight", "灵感"],
    ["question", "问题"],
    ["association", "联想"],
    ["action", "行动"],
    ["doubt", "存疑"]
  ];

  const ENDPOINTS = {
    organize_notes: "/api/organize-notes",
    personal_summary: "/api/personal-summary",
    ask_my_notes: "/api/ask-my-notes"
  };

  let currentFilter = "all";
  let activeAnnotationId = null;

  function api() {
    return window.SmartArchivistAnnotations;
  }

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function labels() {
    return api() && api().getLabels ? api().getLabels() : { type: {}, highlight: {} };
  }

  function getAnnotations() {
    return api() ? api().getAnnotations() : [];
  }

  function countFor(filter, annotations) {
    if (filter === "all") return annotations.length;
    if (filter === "highlight") {
      return annotations.filter(function (ann) { return (ann.annotation_type || "highlight") === "highlight"; }).length;
    }
    return annotations.filter(function (ann) { return ann.annotation_type === filter; }).length;
  }

  function matchesFilter(annotation) {
    if (currentFilter === "all") return true;
    if (currentFilter === "highlight") return (annotation.annotation_type || "highlight") === "highlight";
    return annotation.annotation_type === currentFilter;
  }

  function renderFilters(annotations) {
    const node = document.getElementById("annotationFilters");
    if (!node) return;
    node.innerHTML = "";
    FILTERS.forEach(function (filter) {
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.filter = filter[0];
      button.className = currentFilter === filter[0] ? "active" : "";
      button.textContent = filter[1] + " " + countFor(filter[0], annotations);
      node.appendChild(button);
    });
  }

  function annotationTypeText(annotation) {
    const allLabels = labels();
    const type = annotation.annotation_type || "highlight";
    const highlightType = annotation.highlight_type || "important";
    if (type === "highlight") return allLabels.highlight[highlightType] || "高亮";
    return allLabels.type[type] || type;
  }

  function renderList() {
    const list = document.getElementById("annotationList");
    const countNode = document.querySelector("[data-annotation-count]");
    if (!list) return;
    const annotations = getAnnotations();
    renderFilters(annotations);
    if (countNode) countNode.textContent = annotations.length + " 条批注";

    const filtered = annotations.filter(matchesFilter).sort(function (a, b) {
      return String(b.updated_at || b.created_at || "").localeCompare(String(a.updated_at || a.created_at || ""));
    });

    if (!filtered.length) {
      list.innerHTML = '<div class="annotation-card"><p class="annotation-quote">还没有高亮或批注。</p></div>';
      return;
    }

    list.innerHTML = filtered.map(function (annotation) {
      const classes = [
        "annotation-card",
        annotation.annotation_id === activeAnnotationId ? "active" : "",
        annotation.orphaned ? "orphaned" : ""
      ].filter(Boolean).join(" ");
      const quote = annotation.orphaned ? "原文位置待重新定位：" + (annotation.selected_text || "") : (annotation.selected_text || "整段内容");
      const comment = annotation.comment ? '<p class="annotation-comment">' + escapeHtml(annotation.comment) + "</p>" : "";
      const aiFlag = annotation.include_in_ai_context === false ? "不进入 AI" : "进入 AI";
      return [
        '<article class="' + classes + '" data-annotation-id="' + escapeHtml(annotation.annotation_id) + '">',
        "<header>",
        '<span class="annotation-type">' + escapeHtml(annotationTypeText(annotation)) + "</span>",
        '<span class="annotation-id">' + escapeHtml(annotation.annotation_id) + "</span>",
        "</header>",
        '<p class="annotation-quote">' + escapeHtml(quote) + "</p>",
        comment,
        '<div class="annotation-actions">',
        '<button type="button" data-card-action="locate">定位</button>',
        '<button type="button" data-card-action="edit">编辑</button>',
        '<button type="button" data-card-action="delete">删除</button>',
        '<button type="button" disabled>' + escapeHtml(aiFlag) + "</button>",
        "</div>",
        "</article>"
      ].join("");
    }).join("");
  }

  function activate(annotationId) {
    activeAnnotationId = annotationId;
    if (api()) api().focusAnnotation(annotationId);
    renderList();
  }

  function renderAiResult(title, text, isError) {
    const panel = document.getElementById("aiResultPanel");
    const output = document.getElementById("aiResult");
    if (!panel || !output) return;
    panel.hidden = false;
    const safe = escapeHtml(text || "");
    output.innerHTML = safe.replace(/\bann_[A-Za-z0-9_:-]+\b/g, function (match) {
      return '<button type="button" class="annotation-ref" data-ann-ref="' + escapeHtml(match) + '">' + escapeHtml(match) + "</button>";
    });
    output.dataset.resultType = isError ? "error" : "success";
    panel.querySelector("h3").textContent = title || "AI 二次加工";
  }

  function serverBase() {
    return (window.SMART_ARCHIVIST_API_BASE || localStorage.getItem("smart_archivist_api_base") || "http://127.0.0.1:8765").replace(/\/$/, "");
  }

  function aiPayload(mode) {
    const documentData = window.SmartArchivist && window.SmartArchivist.getDocumentData ? window.SmartArchivist.getDocumentData() : {};
    const annotations = getAnnotations().filter(function (annotation) {
      return annotation.include_in_ai_context !== false;
    });
    return {
      document: documentData,
      annotations: annotations,
      mode: mode,
      question: (document.getElementById("askMyNotesInput") || {}).value || ""
    };
  }

  function buildContextLocally() {
    if (!api()) return;
    renderAiResult("AI Context", JSON.stringify(api().buildClientContext(), null, 2), false);
  }

  async function callAi(mode) {
    if (mode === "build_context") {
      buildContextLocally();
      return;
    }

    const payload = aiPayload(mode);
    if (!payload.annotations.length) {
      renderAiResult("AI 二次加工", "当前没有允许进入 AI 分析的批注。", true);
      return;
    }
    if (mode === "ask_my_notes" && !payload.question.trim()) {
      window.SmartArchivist.toast("请先输入一个问题。", "warn");
      return;
    }

    const endpoint = ENDPOINTS[mode];
    renderAiResult("AI 二次加工", "正在请求本地 AI 服务...", false);
    try {
      const response = await fetch(serverBase() + endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      const data = await response.json().catch(function () { return {}; });
      if (!response.ok) {
        throw new Error(data.error || "AI 服务未配置或请求失败。");
      }
      const result = data.result || data.text || "";
      renderAiResult(mode === "ask_my_notes" ? "Ask My Notes" : "AI 二次加工", result, false);
      if (mode === "organize_notes" || mode === "personal_summary") {
        api().markDistilled(mode, result);
      }
    } catch (error) {
      renderAiResult("AI 二次加工", error.message + "\n\n可先点击“生成 AI Context”，再在已配置的模型环境中处理。", true);
    }
  }

  function bindPanel() {
    document.addEventListener("click", function (event) {
      const filterButton = event.target.closest("[data-filter]");
      if (filterButton) {
        currentFilter = filterButton.dataset.filter;
        renderList();
        return;
      }

      const cardAction = event.target.closest("[data-card-action]");
      if (cardAction) {
        const card = cardAction.closest("[data-annotation-id]");
        const annotationId = card && card.dataset.annotationId;
        if (!annotationId || !api()) return;
        if (cardAction.dataset.cardAction === "locate") activate(annotationId);
        if (cardAction.dataset.cardAction === "edit") api().openEditor(annotationId);
        if (cardAction.dataset.cardAction === "delete" && window.confirm("删除这条批注？")) api().deleteAnnotation(annotationId);
        return;
      }

      const card = event.target.closest(".annotation-card[data-annotation-id]");
      if (card && !event.target.closest("button")) {
        activate(card.dataset.annotationId);
        return;
      }

      const aiButton = event.target.closest("[data-ai-action]");
      if (aiButton) {
        callAi(aiButton.dataset.aiAction);
        return;
      }

      const clearButton = event.target.closest('[data-action="clear-ai-result"]');
      if (clearButton) {
        const panel = document.getElementById("aiResultPanel");
        if (panel) panel.hidden = true;
        return;
      }

      const ref = event.target.closest("[data-ann-ref]");
      if (ref && api()) {
        activate(ref.dataset.annRef);
      }
    });

    document.addEventListener("smartarchivist:annotation-activated", function (event) {
      activeAnnotationId = event.detail.annotation_id;
      renderList();
    });
  }

  document.addEventListener("smartarchivist:annotations-updated", renderList);

  document.addEventListener("DOMContentLoaded", function () {
    bindPanel();
    renderList();
  });
})();
