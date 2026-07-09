(function () {
  "use strict";

  const STATUS_LABELS = {
    unread: "待阅读",
    reading: "阅读中",
    annotated: "已批注",
    distilled: "已沉淀"
  };

  const SmartArchivist = window.SmartArchivist || {};
  window.SmartArchivist = SmartArchivist;

  SmartArchivist.getDocumentData = function () {
    const node = document.getElementById("reader-document-data");
    if (!node) return {};
    try {
      return JSON.parse(node.textContent || "{}");
    } catch (error) {
      console.warn("reader metadata parse failed", error);
      return {};
    }
  };

  SmartArchivist.toast = function (message, type) {
    const toast = document.getElementById("toast");
    if (!toast) return;
    toast.textContent = message;
    toast.dataset.type = type || "info";
    toast.hidden = false;
    clearTimeout(SmartArchivist._toastTimer);
    SmartArchivist._toastTimer = setTimeout(function () {
      toast.hidden = true;
    }, 2600);
  };

  SmartArchivist.setReadingStatus = function (status) {
    const label = STATUS_LABELS[status] || STATUS_LABELS.unread;
    document.querySelectorAll("[data-reader-status]").forEach(function (node) {
      node.textContent = label;
      node.dataset.status = status;
    });
    document.dispatchEvent(new CustomEvent("smartarchivist:status", { detail: { status: status } }));
  };

  function applySavedTheme() {
    const saved = localStorage.getItem("smart_archivist_theme");
    if (saved === "dark" || saved === "light") {
      document.documentElement.setAttribute("data-theme", saved);
    }
  }

  function toggleTheme() {
    const current = document.documentElement.getAttribute("data-theme");
    const next = current === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("smart_archivist_theme", next);
  }

  function toggleSidebar() {
    const sidebar = document.getElementById("sidebar");
    if (sidebar) sidebar.classList.toggle("collapsed");
  }

  function openMobileSidebar() {
    const sidebar = document.getElementById("sidebar");
    const overlay = document.querySelector(".sidebar-overlay");
    if (sidebar) sidebar.classList.add("open");
    if (overlay) overlay.classList.add("show");
  }

  function closeMobileSidebar() {
    const sidebar = document.getElementById("sidebar");
    const overlay = document.querySelector(".sidebar-overlay");
    if (sidebar) sidebar.classList.remove("open");
    if (overlay) overlay.classList.remove("show");
  }

  function toggleMobileSidebar() {
    const sidebar = document.getElementById("sidebar");
    if (!sidebar || !sidebar.classList.contains("open")) openMobileSidebar();
    else closeMobileSidebar();
  }

  function toggleInsightPanel() {
    const panel = document.getElementById("insight-panel");
    if (panel) panel.classList.toggle("open");
  }

  function collapseInsightPanel() {
    const panel = document.getElementById("insight-panel");
    if (!panel) return;
    if (window.matchMedia("(max-width: 1100px)").matches) {
      panel.classList.remove("open");
    } else {
      panel.classList.toggle("collapsed");
    }
  }

  function buildToc() {
    const article = document.getElementById("reader-article");
    const nav = document.getElementById("sidebarNav");
    const dots = document.getElementById("sidebarDots");
    if (!article || !nav || !dots) return [];

    const headings = Array.from(article.querySelectorAll(".kb-section > h2"));
    nav.innerHTML = "";
    dots.innerHTML = "";

    headings.forEach(function (heading, index) {
      const section = heading.closest(".kb-section");
      if (!section) return;
      const id = section.id || "section-" + (index + 1);
      section.id = id;

      const link = document.createElement("a");
      link.href = "#" + id;
      link.innerHTML = '<span class="toc-num">' + String(index + 1).padStart(2, "0") + "</span><span></span>";
      link.querySelector("span:last-child").textContent = heading.textContent;
      link.addEventListener("click", function () {
        closeMobileSidebar();
      });
      nav.appendChild(link);

      const dot = document.createElement("a");
      dot.href = "#" + id;
      dot.dataset.title = heading.textContent;
      dot.setAttribute("aria-label", heading.textContent);
      dots.appendChild(dot);
    });

    return headings.map(function (heading) {
      return heading.closest(".kb-section");
    }).filter(Boolean);
  }

  function activateToc(id) {
    if (!id) return;
    document.querySelectorAll(".sidebar-nav a, .sidebar-dots a").forEach(function (link) {
      link.classList.toggle("active", link.getAttribute("href") === "#" + id);
    });
  }

  function observeSections(sections) {
    const dots = document.getElementById("sidebarDots");
    const hero = document.querySelector(".hero");

    if ("IntersectionObserver" in window && sections.length) {
      const sectionObserver = new IntersectionObserver(function (entries) {
        const visible = entries
          .filter(function (entry) { return entry.isIntersecting; })
          .sort(function (a, b) { return b.intersectionRatio - a.intersectionRatio; })[0];
        if (visible && visible.target) activateToc(visible.target.id);
      }, { rootMargin: "-20% 0px -65% 0px", threshold: [0.05, 0.2, 0.6] });

      sections.forEach(function (section) {
        sectionObserver.observe(section);
      });

      if (hero && dots) {
        const heroObserver = new IntersectionObserver(function (entries) {
          const heroVisible = entries.some(function (entry) { return entry.isIntersecting; });
          dots.classList.toggle("visible", !heroVisible);
        }, { threshold: 0.1 });
        heroObserver.observe(hero);
      }
    } else if (sections[0]) {
      activateToc(sections[0].id);
      if (dots) dots.classList.add("visible");
    }
  }

  function bindActions() {
    document.addEventListener("click", function (event) {
      const button = event.target.closest("[data-action]");
      if (!button) return;
      const action = button.dataset.action;
      if (action === "toggle-theme") toggleTheme();
      if (action === "toggle-sidebar") toggleSidebar();
      if (action === "toggle-mobile-sidebar") toggleMobileSidebar();
      if (action === "close-mobile-sidebar") closeMobileSidebar();
      if (action === "toggle-insight-panel") toggleInsightPanel();
      if (action === "collapse-insight-panel") collapseInsightPanel();
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    applySavedTheme();
    bindActions();
    const sections = buildToc();
    observeSections(sections);
    const data = SmartArchivist.getDocumentData();
    SmartArchivist.setReadingStatus(data.reading_status || "unread");
  });
})();
