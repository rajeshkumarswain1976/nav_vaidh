/* VAIDH Two-Page Legal Intelligence Frontend Controller
 * Connected to the real VAIDH_APP_DATA v1.0.0 backend handoff bundle.
 */

(function () {
  "use strict";

  const WORKSPACE_SECTIONS = ["overview", "documents", "research", "evidence", "meetings", "evaluation", "sources"];

  // Resolve backend base URL:
  // - If <meta name="vaidh-api-base"> is set, use it.
  // - On localhost or on the backend origin itself, use same-origin "".
  // - On a separate Render Static Site origin, route API calls to the live backend.
  const API_BASE = (function () {
    const meta = document.querySelector('meta[name="vaidh-api-base"]');
    const configured = meta ? (meta.getAttribute("content") || "").trim().replace(/\/+$/, "") : "";
    if (configured) return configured;
    const host = window.location.hostname || "";
    if (host === "127.0.0.1" || host === "localhost" || host === "nav-vaidh.onrender.com" || !host) {
      return "";
    }
    return "https://nav-vaidh.onrender.com";
  })();

  const state = {
    page: "welcome",
    matter: "client_a",
    matterEpoch: 0,
    matterController: null,
    researchController: null,
    systemStatus: null,
    sourcesOffset: 0,
    sourcesLimit: 25,
    evVersion: "v2",
  };

  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    if (attrs) {
      Object.entries(attrs).forEach(([k, v]) => {
        if (v === null || v === undefined || v === false) return;
        if (k === "className") node.className = v;
        else if (k === "textContent") node.textContent = v;
        else if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2).toLowerCase(), v);
        else node.setAttribute(k, v === true ? "" : String(v));
      });
    }
    if (children) {
      (Array.isArray(children) ? children : [children]).forEach((child) => {
        if (child === null || child === undefined || child === false) return;
        node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
      });
    }
    return node;
  }

  function clearNode(node) {
    if (!node) return;
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function announce(msg) {
    const region = document.getElementById("live-announcer");
    if (region) region.textContent = msg;
  }

  function showSourceFeedback(message, kind) {
    const box = document.getElementById("src-feedback");
    if (!box) return;
    if (!message) {
      box.hidden = true;
      box.textContent = "";
      box.className = "inline-feedback";
      return;
    }
    box.hidden = false;
    box.textContent = message;
    box.className = `inline-feedback ${kind ? "inline-feedback--" + kind : ""}`;
  }

  async function apiGet(path, params, signal) {
    const qs = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && String(v) !== "") qs.set(k, String(v));
      });
    }
    const rel = qs.toString() ? `${path}?${qs.toString()}` : path;
    const url = `${API_BASE}${rel}`;
    const res = await fetch(url, { headers: { Accept: "application/json" }, signal });
    const data = await res.json().catch(() => ({ error: "Invalid JSON response." }));
    if (!res.ok) {
      const err = new Error(data.error || `Request failed (${res.status})`);
      err.status = res.status;
      err.payload = data;
      throw err;
    }
    return data;
  }

  function isAbortError(err) { return Boolean(err && err.name === "AbortError"); }

  function buildStateBox(title, detail, badgeText, badgeClass, variant, expectedList) {
    const box = el("div", { className: `state-box ${variant ? "state-box--" + variant : ""}` });
    box.appendChild(el("p", { className: "state-box__title" }, [
      badgeText ? el("span", { className: `badge ${badgeClass || "badge--pending"}`, textContent: badgeText }) : null,
      el("span", { textContent: title }),
    ]));
    if (detail) box.appendChild(el("p", { className: "state-box__detail", textContent: detail }));
    if (expectedList && expectedList.length) {
      const ul = el("ul", { className: "state-box__meta" });
      ul.appendChild(el("li", { textContent: "Expected artifact candidates:" }));
      expectedList.forEach((item) => ul.appendChild(el("li", { textContent: item })));
      box.appendChild(ul);
    }
    return box;
  }

  function buildErrorBox(sectionLabel, err, retryFn) {
    const box = buildStateBox(`Unable to load ${sectionLabel}`, err ? err.message : "Network or server error occurred.", "Error", "badge--unsupported", "");
    if (typeof retryFn === "function") {
      box.appendChild(el("div", { className: "mt-12" }, [el("button", { type: "button", className: "btn btn--secondary btn--sm", textContent: "Retry", onClick: retryFn })]));
    }
    return box;
  }

  function outcomeBadgeClass(outcome) {
    const lower = String(outcome || "").toLowerCase();
    if (lower === "supported" || lower === "passed" || lower === "ready") return "badge--supported";
    if (lower === "unsupported" || lower === "failed" || lower === "cancelled") return "badge--unsupported";
    return "badge--review";
  }

  function setActiveAnchor(sectionId) {
    document.querySelectorAll(".anchor-link").forEach((a) => {
      const active = a.dataset.section === sectionId;
      a.classList.toggle("is-active", active);
      if (active) a.setAttribute("aria-current", "true");
      else a.removeAttribute("aria-current");
    });
  }

  // ------------------------------------------------------------------
  // Drawer (Document Preview with PDF/Pages/OCR/NER/Triage + Resolver)
  // ------------------------------------------------------------------
  let lastFocusedElement = null;

  function openDrawer(eyebrow, title, contentNode) {
    lastFocusedElement = document.activeElement;
    document.getElementById("drawer-eyebrow").textContent = eyebrow;
    document.getElementById("drawer-title").textContent = title;
    const body = document.getElementById("drawer-body");
    clearNode(body);
    body.appendChild(contentNode);
    document.getElementById("drawer-backdrop").hidden = false;
    document.getElementById("detail-drawer").hidden = false;
    document.getElementById("drawer-close").focus();
  }

  function closeDrawer() {
    document.getElementById("drawer-backdrop").hidden = true;
    document.getElementById("detail-drawer").hidden = true;
    if (lastFocusedElement && typeof lastFocusedElement.focus === "function") lastFocusedElement.focus();
  }

  function trapDrawerFocus(e) {
    const drawer = document.getElementById("detail-drawer");
    if (drawer.hidden || e.key !== "Tab") return;
    const focusables = Array.from(drawer.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'));
    if (!focusables.length) return;
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }

  async function resolveAndShowSource(sourceId, versionId) {
    const cleanId = String(sourceId || "").trim();
    if (!cleanId) {
      showSourceFeedback("Enter a Source ID before resolving a citation.", "error");
      return;
    }
    showSourceFeedback("");
    const epoch = state.matterEpoch;
    try {
      const data = await apiGet("/api/resolve-source", { matter: state.matter, source_id: cleanId, version: versionId || "" });
      if (epoch !== state.matterEpoch) return;
      const frag = document.createDocumentFragment();
      if (data.status !== "connected" || !data.source) {
        frag.appendChild(buildStateBox(data.status === "unavailable" ? "Source resolver unavailable" : "Source not found", data.reason || `No authorized record matched '${cleanId}'.`, data.status === "unavailable" ? "Unavailable" : "Not found", "badge--review", "pending"));
      } else {
        const s = data.source;
        if (s.newer_version_notice) {
          frag.appendChild(el("div", { className: "policy-banner policy-banner--review" }, [
            el("span", { className: "badge badge--review", textContent: "Historical Version" }),
            el("span", { textContent: s.newer_version_notice }),
          ]));
        }
        frag.appendChild(el("ul", { className: "kv-list" }, [
          ["Source / Evidence ID", s.source_id || s.id || "Not stated"],
          ["Matter / Scope", s.matter_id || s.visibility || "Not stated"],
          ["Document ID", s.document_id || "Not stated"],
          ["Version ID", s.version_id || "Not stated"],
          ["Locator", s.locator || "Not stated"],
          ["Offsets", s.offsets !== undefined ? JSON.stringify(s.offsets) : "Not stated"],
          ["Content SHA-256", s.sha256 ? String(s.sha256).slice(0, 24) + "…" : "Not stated"],
        ].map(([k, v]) => el("li", {}, [el("strong", { textContent: k }), el("span", { className: "mono", textContent: String(v) })]))));
        frag.appendChild(el("div", { className: "passage-block", textContent: s.text || s.passage || "No source text stored." }));
      }
      openDrawer("Citation Resolver", cleanId, frag);
    } catch (err) {
      if (epoch !== state.matterEpoch || isAbortError(err)) return;
      openDrawer("Citation Resolver", cleanId, buildStateBox(err.status === 403 ? "Access denied by matter isolation" : "Resolution error", err.message, err.status === 403 ? "403 Forbidden" : "Error", "badge--unsupported", ""));
    }
  }

  async function runDecisionTriage(docId, versionId, targetWrap) {
    clearNode(targetWrap);
    targetWrap.appendChild(el("p", { className: "muted-text", textContent: "Running decision triage…" }));
    try {
      const res = await apiGet("/api/decision/evaluate", { matter: state.matter, document_id: docId, version: versionId || "" });
      const ens = res.ensemble || {};
      clearNode(targetWrap);
      targetWrap.appendChild(el("div", { className: "notice-item notice-item--info mt-12" }, [
        el("strong", { textContent: `Triage: ${ens.status || "Unknown"} · Route: ${ens.processing_route || "N/A"}` }),
        el("span", { textContent: `Mode: ${res.mode} · Priority score: ${ens.review_priority_score} · Confidence: ${ens.confidence} · ${ens.rationale || ""}` }),
      ]));
    } catch (err) {
      clearNode(targetWrap);
      targetWrap.appendChild(el("p", { className: "muted-text", textContent: `Triage failed: ${err.message}` }));
    }
  }

  async function previewDocument(docId, versionId) {
    const epoch = state.matterEpoch;
    try {
      const data = await apiGet(`/api/documents/${encodeURIComponent(docId)}`, { matter: state.matter, version: versionId || "" });
      if (epoch !== state.matterEpoch) return;
      const frag = document.createDocumentFragment();
      if (data.status !== "connected" || !data.document) {
        frag.appendChild(buildStateBox("Document preview unavailable", data.reason || "Document not found.", "Unavailable", "badge--pending", "pending"));
        openDrawer("Document Preview", docId, frag);
        return;
      }

      const d = data.document;
      if (d.newer_version_notice) {
        frag.appendChild(el("div", { className: "policy-banner policy-banner--review" }, [
          el("span", { className: "badge badge--review", textContent: "Historical v1" }),
          el("span", { textContent: d.newer_version_notice }),
        ]));
      }
      if (d.review_notice) {
        frag.appendChild(el("div", { className: "policy-banner policy-banner--review" }, [
          el("span", { className: "badge badge--review", textContent: "Review required" }),
          el("span", { textContent: d.review_notice }),
        ]));
      }

      // Version lineage switcher
      if (Array.isArray(d.available_versions) && d.available_versions.length > 1) {
        frag.appendChild(el("div", { className: "version-chips" }, [
          el("span", { className: "muted-text", textContent: "Versions:" }),
          ...d.available_versions.map((v) =>
            el("button", {
              type: "button",
              className: `btn btn--sm ${v === d.version_id ? "btn--primary" : "btn--secondary"}`,
              textContent: v,
              onClick: () => previewDocument(docId, v),
            })
          ),
        ]));
      }

      frag.appendChild(el("ul", { className: "kv-list mt-12" }, [
        ["Filename", d.filename || d.title || docId],
        ["Matter", d.matter_id || "Not stated"],
        ["Type", d.doc_type || "Not stated"],
        ["Language", d.language || "Not stated"],
        ["Version", d.version_id || "Not stated"],
        ["Pages", String(d.page_count || 1)],
        ["Status", d.processing_status || "Not stated"],
        ["SHA-256", d.text_sha256 ? String(d.text_sha256).slice(0, 24) + "…" : "Not stated"],
        ["Duplicate Aliases", Array.isArray(d.aliases) && d.aliases.length ? d.aliases.join(", ") : "None detected"],
      ].map(([k, v]) => el("li", {}, [el("strong", { textContent: k }), el("span", { className: "mono", textContent: String(v) })]))));

      // Optional Jev / Local Decision Triage button
      const triageOut = el("div");
      frag.appendChild(el("div", { className: "mt-12" }, [
        el("button", {
          type: "button",
          className: "btn btn--secondary btn--sm",
          textContent: "Run Document Triage (Local / Optional Jev)",
          onClick: () => runDecisionTriage(docId, d.version_id, triageOut),
        }),
      ]));
      frag.appendChild(triageOut);

      // Original PDF embed when file exists
      if (d.has_pdf) {
        const pdfUrl = `${API_BASE}/api/pdf/${encodeURIComponent(docId)}?matter=${encodeURIComponent(state.matter)}&version=${encodeURIComponent(d.version_id || "")}`;
        frag.appendChild(el("div", { className: "flex-gap-8 mt-16" }, [
          el("a", { href: pdfUrl, target: "_blank", rel: "noopener", className: "btn btn--secondary btn--sm", textContent: "Open original PDF in new tab" }),
        ]));
        frag.appendChild(el("iframe", { src: pdfUrl, title: `Original PDF preview for ${d.filename}`, className: "pdf-frame" }));
      }

      // Page-by-page navigation over extracted text & OCR
      if (Array.isArray(d.pages) && d.pages.length) {
        let idx = 0;
        const pageLabel = el("span", { className: "mono", textContent: "" });
        const pageMeta = el("div", { className: "muted-text mt-12" });
        const pageText = el("div", { className: "passage-block" });
        const prevBtn = el("button", { type: "button", className: "btn btn--secondary btn--sm", textContent: "Previous Page" });
        const nextBtn = el("button", { type: "button", className: "btn btn--secondary btn--sm", textContent: "Next Page" });

        const renderPage = () => {
          const p = d.pages[idx];
          pageLabel.textContent = `Page ${p.page_number || idx + 1} of ${d.pages.length}`;
          pageMeta.textContent = `Method: ${p.extraction_method || "native"} · Quality: ${p.native_quality || "not rated"}` + (p.ocr && p.ocr.confidence ? ` · OCR conf: ${Number(p.ocr.confidence).toFixed(3)}` : "");
          pageText.textContent = p.text || "No extracted text.";
          prevBtn.disabled = idx <= 0;
          nextBtn.disabled = idx >= d.pages.length - 1;
        };
        prevBtn.addEventListener("click", () => { if (idx > 0) { idx -= 1; renderPage(); } });
        nextBtn.addEventListener("click", () => { if (idx < d.pages.length - 1) { idx += 1; renderPage(); } });
        const navChildren = [prevBtn, pageLabel, nextBtn];
        if (d.pages.length > 1) {
          const jumpInput = el("input", { type: "number", min: "1", max: String(d.pages.length), value: "1", className: "text-input page-jump-input", "aria-label": "Jump to page number" });
          const jumpBtn = el("button", { type: "button", className: "btn btn--ghost btn--sm", textContent: "Go" });
          const doJump = () => {
            const target = parseInt(jumpInput.value, 10);
            if (!Number.isNaN(target) && target >= 1 && target <= d.pages.length) { idx = target - 1; renderPage(); }
          };
          jumpBtn.addEventListener("click", doJump);
          jumpInput.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); doJump(); } });
          navChildren.push(jumpInput, jumpBtn);
        }
        renderPage();
        frag.appendChild(el("div", { className: "page-nav-bar" }, navChildren));
        frag.appendChild(pageMeta);
        frag.appendChild(pageText);
      } else if (d.extracted_text) {
        frag.appendChild(el("h4", { className: "serif-h3 mt-16", textContent: "Extracted Corpus Text" }));
        frag.appendChild(el("div", { className: "passage-block", textContent: d.extracted_text.slice(0, 6000) + (d.extracted_text.length > 6000 ? "\n… [truncated in preview; use Sources registry for offsets]" : "") }));
      }

      // Hindi Contract Act Page 2 OCR candidate side-by-side comparison
      if (d.hindi_page2_review) {
        const hr = d.hindi_page2_review;
        frag.appendChild(el("h4", { className: "serif-h3 mt-16", textContent: `Hindi Contract Act p.2 OCR Review (Confidence: ${hr.ocr_confidence ? Number(hr.ocr_confidence).toFixed(3) : "N/A"})` }));
        frag.appendChild(el("div", { className: "ocr-compare-grid" }, [
          el("div", {}, [el("strong", { textContent: `Native Text (${hr.native_characters} chars)` }), el("div", { className: "passage-block", textContent: (hr.native_text || "").slice(0, 1200) })]),
          el("div", {}, [el("strong", { textContent: `OCR Candidate — Unaccepted (${hr.ocr_characters} chars)` }), el("div", { className: "passage-block", textContent: (hr.ocr_candidate_text || "").slice(0, 1200) })]),
        ]));
      }

      // Grouped NER entities with clickable source links
      if (Array.isArray(d.entities) && d.entities.length) {
        const grouped = {};
        d.entities.forEach((ent) => {
          const lbl = ent.label || "ENTITY";
          (grouped[lbl] = grouped[lbl] || []).push(ent);
        });
        frag.appendChild(el("h4", { className: "serif-h3 mt-16", textContent: `Named Entities (${d.entities.length})` }));
        Object.entries(grouped).forEach(([lbl, list]) => {
          frag.appendChild(el("div", { className: "entity-group" }, [
            el("span", { className: "badge badge--info", textContent: `${lbl} (${list.length})` }),
            el("div", { className: "entity-chips" }, list.map((ent) =>
              el("button", {
                type: "button",
                className: "chip-btn",
                title: `Open source p.${ent.page || 1} (${ent.start_char}:${ent.end_char})`,
                textContent: `${ent.entity_text} (p.${ent.page || 1})`,
                onClick: () => resolveAndShowSource(ent.source_id, ent.version_id),
              })
            )),
          ]));
        });
      }

      openDrawer("Document Preview", docId, frag);
    } catch (err) {
      if (epoch !== state.matterEpoch || isAbortError(err)) return;
      openDrawer("Document Preview", docId, buildStateBox(err.status === 403 ? "Access denied" : "Error", err.message, "Blocked", "badge--unsupported", ""));
    }
  }

  // ------------------------------------------------------------------
  // Two-page switching + URL hash routing
  // ------------------------------------------------------------------
  function parseRouteFromLocation() {
    const hash = (window.location.hash || "").replace(/^#/, "").trim().toLowerCase();
    const path = (window.location.pathname || "/").toLowerCase();
    if (WORKSPACE_SECTIONS.includes(hash)) return { page: "workspace", section: hash };
    if (hash === "workspace" || path === "/workspace") return { page: "workspace", section: "overview" };
    return { page: "welcome", section: null };
  }

  function showWorkspaceSection(sectionId, options) {
    const opts = options || {};
    const section = WORKSPACE_SECTIONS.includes(sectionId) ? sectionId : "overview";
    WORKSPACE_SECTIONS.forEach((id) => {
      const node = document.getElementById(id);
      if (node) node.hidden = (id !== section);
    });
    setActiveAnchor(section);
    if (opts.updateHash !== false && window.location.hash !== `#${section}`) {
      window.history.pushState({ page: "workspace", section }, "", `#${section}`);
    }
    window.scrollTo({ top: 0, behavior: opts.instant ? "auto" : "smooth" });
  }

  function initSectionPagers() {
    const labels = {
      overview: "Overview",
      documents: "Documents & Jev",
      research: "Legal Research & Groq",
      evidence: "Evidence & Claims",
      meetings: "Meetings & Minutes",
      evaluation: "Evaluation",
      sources: "Sources & Audit",
    };
    WORKSPACE_SECTIONS.forEach((id, idx) => {
      const sec = document.getElementById(id);
      if (!sec) return;
      const container = sec.querySelector(".container");
      if (!container || container.querySelector(".section-pager")) return;
      const prevId = idx > 0 ? WORKSPACE_SECTIONS[idx - 1] : null;
      const nextId = idx < WORKSPACE_SECTIONS.length - 1 ? WORKSPACE_SECTIONS[idx + 1] : null;
      const pager = el("div", { className: "section-pager" }, [
        prevId
          ? el("button", { type: "button", className: "btn btn--secondary btn--sm", textContent: `← ${labels[prevId]}`, onClick: () => showWorkspaceSection(prevId) })
          : el("span", {}),
        el("span", { className: "muted-text mono", textContent: `Section ${idx + 1} of ${WORKSPACE_SECTIONS.length}` }),
        nextId
          ? el("button", { type: "button", className: "btn btn--primary btn--sm", textContent: `${labels[nextId]} →`, onClick: () => showWorkspaceSection(nextId) })
          : el("button", { type: "button", className: "btn btn--secondary btn--sm", textContent: "Back to Overview", onClick: () => showWorkspaceSection("overview") }),
      ]);
      container.appendChild(pager);
    });
  }

  function showPage(page, targetSection, options) {
    const opts = options || {};
    const updateHash = opts.updateHash !== false;
    state.page = page;
    const welcome = document.getElementById("page-welcome");
    const workspace = document.getElementById("page-workspace");
    const skipLink = document.getElementById("skip-link");

    if (page === "workspace") {
      const section = WORKSPACE_SECTIONS.includes(targetSection) ? targetSection : "overview";
      welcome.hidden = true;
      welcome.classList.remove("is-active");
      workspace.hidden = false;
      workspace.classList.add("is-active");
      document.title = "VAIDH — Legal Intelligence Workspace";
      if (skipLink) skipLink.setAttribute("href", "#workspace-main");
      showWorkspaceSection(section, { updateHash, instant: opts.instant });
      if (!opts.skipReload) loadWorkspaceData();
    } else {
      closeDrawer();
      workspace.hidden = true;
      workspace.classList.remove("is-active");
      welcome.hidden = false;
      welcome.classList.add("is-active");
      document.title = "VAIDH — Evidence-Grounded Legal Intelligence";
      if (skipLink) skipLink.setAttribute("href", "#main-content");
      if (updateHash && window.location.hash !== "#welcome" && window.location.hash !== "") {
        window.history.pushState({ page: "welcome", section: null }, "", "#welcome");
      }
      window.scrollTo({ top: 0, behavior: "auto" });
    }
  }

  function clearMatterSpecificUI() {
    state.matterEpoch += 1;
    if (state.matterController) state.matterController.abort();
    if (state.researchController) state.researchController.abort();
    state.matterController = new AbortController();
    closeDrawer();
    showSourceFeedback("");
    ["doc-filter-q", "doc-filter-type", "doc-filter-lang", "doc-filter-version", "research-query", "groq-query-input", "src-search", "src-resolve-id"].forEach((id) => {
      document.getElementById(id).value = "";
    });
    clearNode(document.getElementById("jev-triage-output"));
    clearNode(document.getElementById("groq-explain-output"));
    document.getElementById("ev-version-select").value = "v2";
    state.evVersion = "v2";
    state.sourcesOffset = 0;

    const resBox = document.getElementById("research-results");
    clearNode(resBox);
    resBox.appendChild(buildStateBox("Matter scope switched — previous research results cleared", "Submit a query to retrieve evidence authorized strictly for the newly selected matter.", "Scope cleared", "badge--info", ""));
    ["ov-public-docs", "ov-public-sources", "ov-private-docs", "ov-private-sources"].forEach((id) => {
      document.getElementById(id).textContent = "—";
    });
    clearNode(document.getElementById("documents-tbody"));
    clearNode(document.getElementById("audit-tbody"));
  }

  // ------------------------------------------------------------------
  // System status & manifest
  // ------------------------------------------------------------------
  async function loadSystemStatus() {
    try {
      const data = await apiGet("/api/status");
      state.systemStatus = data;
      const connected = data.artifact_status.connected_count;
      const total = data.artifact_status.total_expected;
      const isLive = connected > 0;
      document.getElementById("welcome-artifact-pill").textContent = isLive
        ? `${connected}/${total} real backend artefacts connected (v${data.artifact_status.bundle_version || "1.0.0"})`
        : "Awaiting backend handoff artifacts (0 fabricated records)";
      const wsBadge = document.getElementById("ws-artifact-badge");
      wsBadge.textContent = isLive ? `Artefacts: ${connected}/${total} live` : `Artifacts: ${connected}/${total}`;
      wsBadge.className = `status-pill ${isLive ? "status-pill--connected" : "status-pill--pending"}`;

      document.getElementById("artifact-root-summary").textContent =
        `Artifact root: ${data.artifact_status.artifact_root_label} · Mode: ${data.artifact_status.mode} · Load time: ${data.artifact_status.load_ms || 0} ms. ` +
        (data.artifact_status.warnings || []).join(" ");

      const tbody = document.getElementById("artifact-manifest-body");
      clearNode(tbody);
      data.artifact_status.artifacts.forEach((a) => {
        tbody.appendChild(el("tr", {}, [
          el("td", {}, [el("strong", { textContent: a.label }), el("div", { className: "muted-text", textContent: a.required_for })]),
          el("td", { textContent: a.category }),
          el("td", {}, [el("span", { className: `badge badge--${a.status}`, textContent: a.status })]),
          el("td", { className: "mono", textContent: (a.relative_path || a.expected_candidates.slice(0, 2).join(", ")) + (a.record_count !== null && a.record_count !== undefined ? ` (${a.record_count})` : "") }),
        ]));
      });
      document.getElementById("hindi-ocr-banner").hidden = Boolean(data.hindi_contract_act_page_2_accepted);

      // Update live subsystem readiness chips & Jev/Groq badges honestly from /api/status
      const setChip = (id, text, cls) => {
        const node = document.getElementById(id);
        if (!node) return;
        node.textContent = text;
        node.className = `badge ${cls}`;
      };
      setChip("chip-data-status", isLive ? `${connected}/${total} live` : "Awaiting data", isLive ? "badge--supported" : "badge--pending");
      setChip("chip-search-status", isLive ? "BM25 + Graph live" : "Awaiting index", isLive ? "badge--supported" : "badge--pending");

      const jev = data.jev_status || {};
      const jevMode = jev.mode || "local_only";
      const jevActive = jevMode === "active";
      setChip("chip-jev-status", jevActive ? "Jev + Local active" : "Local router active", jevActive ? "badge--supported" : "badge--info");
      setChip("jev-panel-badge", jevActive ? "Jev + Local Active" : `Local Only (${jevMode})`, jevActive ? "badge--supported" : "badge--info");

      const groq = data.groq_status || {};
      const groqActive = groq.mode === "active";
      setChip("chip-groq-status", groqActive ? "Groq active" : "Awaiting key", groqActive ? "badge--supported" : "badge--pending");
      setChip("groq-panel-badge", groqActive ? `Groq Ready (${groq.model || "LLM"})` : `Optional (${groq.mode || "not configured"})`, groqActive ? "badge--supported" : "badge--pending");
    } catch (err) {
      document.getElementById("welcome-artifact-pill").textContent = "Backend status check failed";
    }
  }

  // ------------------------------------------------------------------
  // 1. Overview
  // ------------------------------------------------------------------
  async function loadOverview() {
    const epoch = state.matterEpoch;
    const signal = state.matterController ? state.matterController.signal : undefined;
    try {
      const data = await apiGet("/api/overview", { matter: state.matter }, signal);
      if (epoch !== state.matterEpoch) return;
      document.getElementById("overview-matter-desc").textContent = data.matter_description;
      document.getElementById("ov-selected-label").textContent = data.matter_label;
      document.getElementById("ov-public-docs").textContent = data.shared_corpus.document_count !== null ? String(data.shared_corpus.document_count) : "Not connected";
      document.getElementById("ov-public-sources").textContent = data.shared_corpus.source_count !== null ? data.shared_corpus.source_count.toLocaleString() : "Not connected";
      document.getElementById("ov-private-docs").textContent = data.selected_matter.is_public_only ? "Excluded" : (data.selected_matter.private_document_count !== null ? String(data.selected_matter.private_document_count) : "Not connected");
      document.getElementById("ov-private-sources").textContent = data.selected_matter.authorized_source_count !== null ? data.selected_matter.authorized_source_count.toLocaleString() : "Not connected";

      const notices = document.getElementById("ov-notices");
      clearNode(notices);
      (data.manual_review_notices || []).forEach((n) => {
        notices.appendChild(el("div", { className: `notice-item notice-item--${n.severity}` }, [
          el("strong", { textContent: n.title }),
          el("span", { textContent: n.detail }),
        ]));
      });
      const act = document.getElementById("ov-activity");
      clearNode(act);
      (data.recent_activity || []).forEach((item) => {
        act.appendChild(el("li", {}, [
          el("span", { textContent: `${item.action} · ${item.target}` }),
          el("span", { className: "activity-meta", textContent: item.timestamp.replace("T", " ").replace("Z", "") }),
        ]));
      });
    } catch (err) {
      if (epoch !== state.matterEpoch || isAbortError(err)) return;
      const notices = document.getElementById("ov-notices");
      clearNode(notices);
      notices.appendChild(buildErrorBox("workspace overview", err, loadOverview));
    }
  }

  // ------------------------------------------------------------------
  // 2. Documents
  // ------------------------------------------------------------------
  async function loadDocuments() {
    const epoch = state.matterEpoch;
    const signal = state.matterController ? state.matterController.signal : undefined;
    const stateEl = document.getElementById("documents-state");
    const tableWrap = document.getElementById("documents-table-wrap");
    const tbody = document.getElementById("documents-tbody");
    try {
      const data = await apiGet("/api/documents", {
        matter: state.matter,
        q: document.getElementById("doc-filter-q").value.trim(),
        type: document.getElementById("doc-filter-type").value,
        language: document.getElementById("doc-filter-lang").value,
        version: document.getElementById("doc-filter-version").value,
      }, signal);
      if (epoch !== state.matterEpoch) return;
      clearNode(stateEl);
      clearNode(tbody);

      const populateSelect = (id, label, values) => {
        const sel = document.getElementById(id);
        const prev = sel.value;
        clearNode(sel);
        sel.appendChild(el("option", { value: "", textContent: label }));
        values.forEach((v) => sel.appendChild(el("option", { value: v, textContent: v })));
        if (values.includes(prev)) sel.value = prev;
      };
      populateSelect("doc-filter-type", "All types", data.facets.types || []);
      populateSelect("doc-filter-lang", "All languages", data.facets.languages || []);
      populateSelect("doc-filter-version", "All versions", data.facets.versions || []);

      if (data.status !== "connected") {
        tableWrap.hidden = true;
        stateEl.hidden = false;
        stateEl.appendChild(buildStateBox("Document corpus not connected", data.reason, "Pending Artifact", "badge--pending", "pending", data.expected_artifacts));
        return;
      }
      if (!data.documents.length) {
        tableWrap.hidden = true;
        stateEl.hidden = false;
        stateEl.appendChild(buildStateBox("No matching authorized documents", "Use Reset or adjust filters / matter scope.", "0 matches", "badge--info", ""));
        return;
      }
      stateEl.hidden = false;
      stateEl.appendChild(el("p", { className: "muted-text", textContent: `Showing ${data.documents.length} of ${data.total_matched || data.documents.length} matching authorized documents (${data.total_authorized || data.documents.length} total in scope).` }));
      tableWrap.hidden = false;

      const jevSel = document.getElementById("jev-doc-select");
      clearNode(jevSel);
      jevSel.appendChild(el("option", { value: "", textContent: "Select an authorized document…" }));
      data.documents.forEach((doc) => {
        const docId = doc.document_id || "";
        const ver = doc.version_id || "v1";
        jevSel.appendChild(el("option", { value: `${docId}::${ver}`, textContent: `${doc.filename || docId} (${ver} · ${doc.matter_id || "public"})` }));
      });

      data.documents.forEach((doc) => {
        const docId = doc.document_id || "";
        const ver = doc.version_id || "v1";
        const statusText = doc.page_2_review_status || doc.processing_status || "Indexed";
        const badgeCls = statusText.toLowerCase().includes("review") ? "badge--review" : "badge--supported";
        tbody.appendChild(el("tr", {}, [
          el("td", {}, [
            el("strong", { textContent: doc.filename || docId }),
            doc.aliases && doc.aliases.length ? el("div", { className: "muted-text", textContent: `Duplicate alias: ${doc.aliases.join(", ")}` }) : null,
            doc.newer_version_notice ? el("div", { className: "muted-text", textContent: doc.newer_version_notice }) : null,
          ]),
          el("td", { className: "mono", textContent: doc.matter_id || "public" }),
          el("td", { textContent: doc.doc_type || "Not stated" }),
          el("td", { textContent: doc.language || "Not stated" }),
          el("td", { className: "mono", textContent: ver }),
          el("td", {}, [el("span", { className: `badge ${badgeCls}`, textContent: statusText })]),
          el("td", {}, [el("button", { type: "button", className: "btn btn--secondary btn--sm", textContent: doc.has_pdf ? "Open PDF" : "Preview", onClick: () => previewDocument(docId, ver) })]),
        ]));
      });
    } catch (err) {
      if (epoch !== state.matterEpoch || isAbortError(err)) return;
      tableWrap.hidden = true;
      stateEl.hidden = false;
      clearNode(stateEl);
      stateEl.appendChild(buildErrorBox("documents", err, loadDocuments));
    }
  }

  // ------------------------------------------------------------------
  // 3. Legal Research
  // ------------------------------------------------------------------
  async function executeResearch(e) {
    if (e) e.preventDefault();
    const query = document.getElementById("research-query").value.trim();
    const box = document.getElementById("research-results");
    if (state.researchController) state.researchController.abort();
    state.researchController = new AbortController();
    const epoch = state.matterEpoch;

    clearNode(box);
    box.appendChild(el("div", { className: "state-box", textContent: "Searching authorized corpus…" }));
    try {
      const data = await apiGet("/api/research", {
        matter: state.matter,
        q: query,
        court: document.getElementById("res-court").value.trim(),
        date: document.getElementById("res-date").value.trim(),
        type: document.getElementById("res-type").value.trim(),
        method: document.getElementById("res-method").value,
        reranker: document.getElementById("res-reranker").value,
        graph: document.getElementById("res-graph").checked ? "true" : "false",
      }, state.researchController.signal);
      if (epoch !== state.matterEpoch) return;

      clearNode(box);
      box.appendChild(buildStateBox(data.abstained ? "Evidence-based abstention" : "Retrieved evidence summary", data.response_summary, data.abstained ? "Abstained" : "Evidence Retrieved", data.abstained ? "badge--review" : "badge--supported", data.abstained ? "pending" : ""));

      if (data.supporting_evidence && data.supporting_evidence.length) {
        box.appendChild(el("h3", { className: "serif-h3 mt-20", textContent: `Supporting evidence (${data.supporting_evidence.length})` }));
        data.supporting_evidence.forEach((ev) => box.appendChild(renderEvidenceCard(ev)));
      }
      if (data.opposing_or_limiting_evidence && data.opposing_or_limiting_evidence.length) {
        box.appendChild(el("h3", { className: "serif-h3 mt-20", textContent: `Opposing / limiting evidence (${data.opposing_or_limiting_evidence.length})` }));
        data.opposing_or_limiting_evidence.forEach((ev) => box.appendChild(renderEvidenceCard(ev)));
      }
      if ((data.missing_information && data.missing_information.length) || (data.limitations && data.limitations.length)) {
        box.appendChild(el("div", { className: "panel mt-16" }, [
          el("h4", { className: "panel__title", textContent: "Missing information & limitations" }),
          el("ul", { className: "kv-list" }, [
            ...(data.missing_information || []).map((m) => el("li", {}, [el("span", { textContent: m })])),
            ...(data.limitations || []).map((m) => el("li", {}, [el("span", { className: "muted-text", textContent: m })])),
          ]),
        ]));
      }
      if (data.graph && data.graph.requested) {
        const gp = el("div", { className: "panel mt-12" }, [
          el("h4", { className: "panel__title", textContent: "Source-backed knowledge graph" }),
          el("p", { className: "muted-text", textContent: data.graph.message }),
        ]);
        if (Array.isArray(data.graph.verified_path) && data.graph.verified_path.length) {
          gp.appendChild(el("div", { className: "policy-banner mt-12" }, [
            el("span", { className: "badge badge--supported", textContent: "Verified 2-Hop Path" }),
            el("span", { className: "mono", textContent: data.graph.verified_path.join(" → ") }),
          ]));
          if (Array.isArray(data.graph.path_edge_evidence) && data.graph.path_edge_evidence.length) {
            gp.appendChild(el("ul", { className: "kv-list mt-12" }, data.graph.path_edge_evidence.map((edge) =>
              el("li", {}, [
                el("span", { textContent: `${edge.relation}: ${edge.source_node} → ${edge.target_node}` }),
                el("span", { className: "mono", textContent: `${edge.support_passage_id || edge.supporting_document_id} (${edge.support_start_char}:${edge.support_end_char})` }),
              ])
            )));
          }
        }
        if (Array.isArray(data.graph.edges) && data.graph.edges.length) {
          gp.appendChild(el("ul", { className: "kv-list mt-12" }, data.graph.edges.map((edge) =>
            el("li", {}, [
              el("span", { textContent: `${edge.source_node} → ${edge.relation} → ${edge.target_node}` }),
              el("span", { className: "mono", textContent: edge.support_passage_id || edge.supporting_document_id || "verified" }),
            ])
          )));
        }
        box.appendChild(gp);
      }
      box.appendChild(el("details", { className: "disclosure" }, [
        el("summary", { textContent: "Retrieval diagnostics (BM25, dense, RRF, reranker, graph)" }),
        el("div", { className: "disclosure__body" }, [
          el("ul", { className: "kv-list" }, Object.entries(data.diagnostics || {}).map(([k, v]) =>
            el("li", {}, [el("strong", { textContent: k }), el("span", { className: "mono", textContent: String(v) })])
          )),
        ]),
      ]));
    } catch (err) {
      if (epoch !== state.matterEpoch || isAbortError(err)) return;
      clearNode(box);
      box.appendChild(buildErrorBox("legal research", err, () => executeResearch()));
    }
  }

  function renderEvidenceCard(ev) {
    const srcId = ev.source_id || ev.id || "";
    const verId = ev.version_id || ev.version || "";
    return el("article", { className: "evidence-card" }, [
      el("div", { className: "evidence-card__head" }, [
        el("h4", { className: "evidence-card__title", textContent: ev.title || srcId || "Source Passage" }),
        ev.score !== undefined && ev.score !== null ? el("span", { className: "badge badge--info", textContent: `#${ev.rank || "?"} · ${ev.score_label || "score"}: ${ev.score}` }) : null,
      ]),
      el("div", { className: "evidence-card__meta" }, [
        el("span", { textContent: `source_id=${srcId || "N/A"}` }),
        el("span", { textContent: `matter=${ev.matter_id || "public"}` }),
        el("span", { textContent: `doc=${ev.document_id || "N/A"}` }),
        el("span", { textContent: `ver=${verId || "N/A"}` }),
        el("span", { textContent: `loc=${ev.locator || "N/A"}` }),
      ]),
      el("p", { className: "evidence-card__passage", textContent: ev.passage || ev.text || "" }),
      srcId ? el("button", { type: "button", className: "btn btn--secondary btn--sm", textContent: "Open original source", onClick: () => resolveAndShowSource(srcId, verId) }) : null,
    ]);
  }

  // ------------------------------------------------------------------
  // 4. Evidence Review & Claim Verification
  // ------------------------------------------------------------------
  async function loadEvidence() {
    const epoch = state.matterEpoch;
    const signal = state.matterController ? state.matterController.signal : undefined;
    const verSelect = document.getElementById("ev-version-select");
    const payWrap = document.getElementById("ev-payments-container");
    const claimsWrap = document.getElementById("ev-claims-container");
    const requestedVersion = state.matter === "client_a" ? (verSelect.value || "v2") : "";

    try {
      const data = await apiGet("/api/evidence", { matter: state.matter, version: requestedVersion }, signal);
      if (epoch !== state.matterEpoch) return;
      verSelect.disabled = state.matter !== "client_a";
      const noticeEl = document.getElementById("ev-version-notice");
      noticeEl.hidden = !data.newer_version_notice;
      noticeEl.textContent = data.newer_version_notice || "";

      clearNode(payWrap);
      if (data.status === "restricted_scope") {
        payWrap.appendChild(buildStateBox("Client A evidence restricted", data.reason, "Matter Restricted", "badge--info", "restricted"));
        clearNode(claimsWrap);
        claimsWrap.appendChild(buildStateBox("Claim checks restricted", data.reason, "Matter Restricted", "badge--info", "restricted"));
        return;
      }

      if (!data.payment_comparison || !data.payment_comparison.available) {
        payWrap.appendChild(buildStateBox("Payment comparison artifact not connected", data.reason, "Pending Artifact", "badge--pending", "pending", data.expected_artifacts));
      } else {
        const sbs = data.payment_comparison.side_by_side || [];
        if (sbs.length) {
          payWrap.appendChild(el("div", { className: "table-wrap" }, [
            el("table", { className: "data-table" }, [
              el("thead", {}, [el("tr", {}, ["Field", "Petition (v1)", `Response (${data.selected_version})`, "Sources"].map((h) => el("th", { textContent: h })))]),
              el("tbody", {}, sbs.map((r) => el("tr", {}, [
                el("td", {}, [el("strong", { textContent: r.field })]),
                el("td", { textContent: r.petition_value }),
                el("td", { textContent: r.reply_value }),
                el("td", {}, [
                  el("div", { className: "flex-gap-8" }, [
                    r.petition_source_id ? el("button", { type: "button", className: "btn btn--ghost btn--sm", textContent: "Petition", onClick: () => resolveAndShowSource(r.petition_source_id, r.petition_version_id) }) : null,
                    r.reply_source_id ? el("button", { type: "button", className: "btn btn--ghost btn--sm", textContent: `Reply ${r.reply_version_id || ""}`, onClick: () => resolveAndShowSource(r.reply_source_id, r.reply_version_id) }) : null,
                  ]),
                ]),
              ]))),
            ]),
          ]));
        }

        const diffs = data.payment_comparison.version_differences || [];
        if (diffs.length) {
          payWrap.appendChild(el("h4", { className: "serif-h3 mt-16", textContent: "Version differences (v1 vs v2)" }));
          payWrap.appendChild(el("div", { className: "table-wrap mt-12" }, [
            el("table", { className: "data-table" }, [
              el("thead", {}, [el("tr", {}, ["Field", "v1 (Immutable Historical)", "v2 (Current Active)", "Citation"].map((h) => el("th", { textContent: h })))]),
              el("tbody", {}, diffs.map((d) => el("tr", {}, [
                el("td", { textContent: d.field }),
                el("td", { className: "mono", textContent: d.v1 }),
                el("td", { className: "mono", textContent: d.v2 }),
                el("td", {}, [d.source_id ? el("button", { type: "button", className: "btn btn--ghost btn--sm", textContent: d.source_id, onClick: () => resolveAndShowSource(d.source_id, d.version_id) }) : el("span", { textContent: "N/A" })]),
              ]))),
            ]),
          ]));
        }
      }

      clearNode(claimsWrap);
      if (data.status !== "connected" || !data.claims.length) {
        claimsWrap.appendChild(buildStateBox("Claim verification checks awaiting artifact (9 expected)", data.claim_policy.uncertainty_rule, "Pending Artifact", "badge--pending", "pending"));
      } else {
        // Explicit evidence-interpretation distinctions
        claimsWrap.appendChild(el("div", { className: "evidence-distinctions" }, [
          el("div", {}, [el("strong", { textContent: "Assertion ≠ Court Finding: " }), el("span", { textContent: "A party document records that party's assertion, not a judicial finding." })]),
          el("div", {}, [el("strong", { textContent: "Supported ≠ Payment Proven: " }), el("span", { textContent: "A cited passage supporting an assertion does not prove the asserted payment actually occurred." })]),
          el("div", {}, [el("strong", { textContent: "Response Version Dates: " }), el("span", { textContent: "Client A response v1 states 28 March 2026; corrected active response v2 states 30 March 2026." })]),
          el("div", {}, [el("strong", { textContent: "Missing Petition Date: " }), el("span", { textContent: "The petition payment receipt date remains missing / Not stated (15 March 2026 is an invoice due date)." })]),
        ]));

        // Compact benchmark summary bar directly from claim_metrics.json
        const cm = data.claim_metrics;
        if (cm) {
          const dc = cm.decision_counts || {};
          const accPct = (cm.accuracy * 100).toFixed(2);
          const correctNum = Math.round(cm.accuracy * cm.cases);
          claimsWrap.appendChild(el("div", { className: "policy-banner policy-banner--review mt-12" }, [
            el("span", { className: "badge badge--info", textContent: `Benchmark: ${accPct}% (${correctNum}/${cm.cases})` }),
            el("span", { textContent: `False acceptances: ${cm.false_acceptances} · Supported: ${dc.supported ?? 0}/${cm.cases} · Unsupported: ${dc.unsupported ?? 0}/${cm.cases} · Needs Review: ${dc["needs review"] ?? 0}/${cm.cases} (undecided abstention; counted separately and not counted as correct for accuracy).` }),
          ]));
        }

        claimsWrap.appendChild(el("div", { className: "table-wrap mt-12" }, [
          el("table", { className: "data-table" }, [
            el("thead", {}, [el("tr", {}, ["ID", "Claim", "Outcome", "Source Found", "Explanation", "Citation"].map((h) => el("th", { textContent: h })))]),
            el("tbody", {}, data.claims.map((c) => el("tr", {}, [
              el("td", { className: "mono", textContent: c.claim_id || "—" }),
              el("td", {}, [el("div", { textContent: c.claim }), c.counterfactual_of ? el("div", { className: "muted-text", textContent: `Counterfactual of ${c.counterfactual_of}` }) : null]),
              el("td", {}, [el("span", { className: `badge ${outcomeBadgeClass(c.outcome)}`, textContent: c.outcome })]),
              el("td", {}, [el("span", { className: `badge ${c.source_found_and_resolved ? "badge--supported" : "badge--review"}`, textContent: c.source_found_and_resolved ? "Yes" : "No" })]),
              el("td", { textContent: c.rationale || "Not stated" }),
              el("td", {}, [c.source_id ? el("button", { type: "button", className: "btn btn--ghost btn--sm", textContent: `${c.source_id} (${c.version_id || "v1"})`, onClick: () => resolveAndShowSource(c.source_id, c.version_id) }) : el("span", { className: "muted-text", textContent: "Not available" })]),
            ]))),
          ]),
        ]));

        // Dedicated Needs Review detail cards (C07-C09)
        const nrClaims = data.claims.filter((c) => String(c.outcome || "").toLowerCase() === "needs review");
        if (nrClaims.length) {
          claimsWrap.appendChild(el("h4", { className: "serif-h3 mt-20", textContent: `Needs Review — Abstention Details (${nrClaims.length} of ${data.claims.length})` }));
          claimsWrap.appendChild(el("p", { className: "muted-text", textContent: "Needs Review means the checker abstained because it could not establish a reliable conclusion from available evidence. It does not mean Unsupported." }));
          claimsWrap.appendChild(el("div", { className: "needs-review-grid" }, nrClaims.map((c) => el("article", { className: "nr-card" }, [
            el("div", { className: "nr-card__head" }, [
              el("strong", { textContent: `${c.claim_id}: ${c.claim}` }),
              el("span", { className: "badge badge--review", textContent: "Needs Review" }),
            ]),
            el("div", {}, [el("strong", { textContent: "Exact reason for abstention: " }), el("span", { textContent: c.rationale })]),
            el("div", { className: "nr-card__meta" }, [
              el("div", {}, [el("strong", { textContent: "Source found & resolved: " }), el("span", { textContent: c.source_found_and_resolved ? "Yes (passage accessible)" : "No (source_record_not_found)" })]),
              el("div", {}, [
                el("strong", { textContent: "Citation: " }),
                c.source_id
                  ? el("button", { type: "button", className: "btn btn--ghost btn--sm", textContent: `${c.source_id} (${c.version_id || "v1"})`, onClick: () => resolveAndShowSource(c.source_id, c.version_id) })
                  : el("span", { textContent: "Not available" }),
              ]),
            ]),
            el("div", { className: "mt-12" }, [el("strong", { textContent: "Next action for human review: " }), el("span", { textContent: c.next_review_action || "Inspect manually." })]),
          ]))));
        }
      }
    } catch (err) {
      if (epoch !== state.matterEpoch || isAbortError(err)) return;
      clearNode(payWrap);
      payWrap.appendChild(buildErrorBox("evidence review", err, loadEvidence));
    }
  }

  // ------------------------------------------------------------------
  // 5. Meeting Intelligence & Minutes (with inline span highlight!)
  // ------------------------------------------------------------------
  function highlightTranscriptSpan(spanId) {
    if (!spanId) return;
    document.querySelectorAll(".span-item--highlighted").forEach((n) => n.classList.remove("span-item--highlighted"));
    const target = document.getElementById(`span-${spanId}`);
    if (!target) return;
    target.classList.add("span-item--highlighted");
    target.scrollIntoView({ behavior: "smooth", block: "center" });
    announce(`Highlighted transcript span ${spanId}.`);
  }

  function renderMinutesCategory(title, items) {
    return el("div", { className: "panel" }, [
      el("h3", { className: "panel__title", textContent: `${title} (${items.length})` }),
      items.length
        ? el("ul", { className: "kv-list" }, items.map((item) => el("li", {}, [
            el("div", {}, [
              el("div", { textContent: item.text || "Not stated" }),
              item.status_at_meeting_end ? el("div", { className: "muted-text", textContent: `Status at meeting end: ${item.status_at_meeting_end}` }) : null,
              item.superseding_or_cancelling_span ? (() => {
                const sid = typeof item.superseding_or_cancelling_span === "object" ? (item.superseding_or_cancelling_span.span_id || "") : String(item.superseding_or_cancelling_span);
                return sid ? el("button", { type: "button", className: "chip-btn mt-12", textContent: `Revised/cancelled by ${sid}`, onClick: () => highlightTranscriptSpan(sid) }) : null;
              })() : null,
            ]),
            item.span_id ? el("button", { type: "button", className: "btn btn--ghost btn--sm", textContent: item.span_id, onClick: () => highlightTranscriptSpan(item.span_id) }) : el("span", { className: "muted-text", textContent: "N/A" }),
          ])))
        : el("p", { className: "muted-text", textContent: `None recorded.` }),
    ]);
  }

  async function loadMeetings() {
    const epoch = state.matterEpoch;
    const signal = state.matterController ? state.matterController.signal : undefined;
    const wrap = document.getElementById("meetings-container");
    const evalDetail = document.getElementById("meeting-eval-detail");
    try {
      const data = await apiGet("/api/meetings", { matter: state.matter }, signal);
      if (epoch !== state.matterEpoch) return;

      const rolesWrap = document.getElementById("meeting-roles-list");
      clearNode(rolesWrap);
      (data.roles || []).forEach((role) => rolesWrap.appendChild(el("span", { className: "role-tag", textContent: role })));

      clearNode(evalDetail);
      if (data.model_evaluation) {
        const me = data.model_evaluation;
        evalDetail.appendChild(el("ul", { className: "kv-list" }, [
          ["Model", me.model_id],
          ["Selected Epoch", String(me.selected_epoch_by_dev_macro_f1)],
          ["Best Dev Macro-F1", me.best_dev_macro_f1 ? me.best_dev_macro_f1.toFixed(4) : "N/A"],
          ["Initial Public Macro-F1", me.initial_public_metrics ? me.initial_public_metrics.macro_f1.toFixed(4) : "N/A"],
          ["Fine-tuned Public Macro-F1", me.finetuned_public_metrics ? me.finetuned_public_metrics.macro_f1.toFixed(4) : "N/A"],
          ["Client A excluded from training", String(me.client_a_meeting_excluded_from_training)],
        ].map(([k, v]) => el("li", {}, [el("strong", { textContent: k }), el("span", { className: "mono", textContent: v })]))));
      } else {
        evalDetail.textContent = "Classifier evaluation metrics are not connected.";
      }

      clearNode(wrap);
      if (data.status === "restricted_scope") {
        wrap.appendChild(buildStateBox("Private meeting isolated to Client A scope", data.message, "Matter Restricted", "badge--info", "restricted"));
        return;
      }
      if (data.status !== "connected") {
        wrap.appendChild(buildStateBox("Meeting intelligence artifact not connected", data.message, "Pending Artifact", "badge--pending", "pending", data.expected_artifacts));
        return;
      }

      const mins = data.minutes || {};
      wrap.appendChild(el("div", { className: "panel" }, [
        el("h3", { className: "panel__title", textContent: `Structured Action Items (${(mins.actions || []).length}) · Meeting Date: ${data.meeting_date || "Not stated"}` }),
        (mins.actions || []).length
          ? el("div", { className: "table-wrap" }, [
              el("table", { className: "data-table" }, [
                el("thead", {}, [el("tr", {}, ["Action", "Owner", "Deadline", "Status & Revisions", "Span"].map((h) => el("th", { textContent: h })))]),
                el("tbody", {}, mins.actions.map((a) => el("tr", {}, [
                  el("td", { textContent: a.text || "Not stated" }),
                  el("td", { textContent: a.owner || "Not stated" }),
                  el("td", { textContent: a.deadline || "Not stated" }),
                  el("td", {}, [
                    el("span", { className: `badge ${outcomeBadgeClass(a.status_at_meeting_end)}`, textContent: a.status_at_meeting_end || "Open" }),
                    a.superseding_or_cancelling_span ? (() => {
                      const sid = typeof a.superseding_or_cancelling_span === "object" ? (a.superseding_or_cancelling_span.span_id || "") : String(a.superseding_or_cancelling_span);
                      return sid ? el("div", { className: "mt-12" }, [el("button", { type: "button", className: "chip-btn", textContent: `→ ${sid}`, onClick: () => highlightTranscriptSpan(sid) })]) : null;
                    })() : null,
                  ]),
                  el("td", {}, [a.span_id ? el("button", { type: "button", className: "btn btn--ghost btn--sm", textContent: a.span_id, onClick: () => highlightTranscriptSpan(a.span_id) }) : el("span", { textContent: "N/A" })]),
                ]))),
              ]),
            ])
          : el("p", { className: "muted-text", textContent: "No action items recorded." }),
      ]));

      wrap.appendChild(el("div", { className: "minutes-grid" }, [
        renderMinutesCategory("Decisions", mins.decisions || []),
        renderMinutesCategory("Relevant Facts", mins.facts || []),
        renderMinutesCategory("Document & Evidence Status", mins.required_documents || []),
        renderMinutesCategory("Recommendations", mins.recommendations || []),
        renderMinutesCategory("Deadlines", mins.dates || []),
        renderMinutesCategory("Open Questions", mins.open_questions || []),
        renderMinutesCategory("Risks", mins.risks || []),
        renderMinutesCategory("Scheduled Events", mins.scheduled_events || []),
      ]));

      const spans = data.transcript_spans || [];
      if (spans.length) {
        wrap.appendChild(el("div", { className: "panel mt-16" }, [
          el("h3", { className: "panel__title", textContent: `Client A Transcript & Predicted Roles (${spans.length} spans)` }),
          el("div", { className: "span-list" }, spans.map((sp) => el("div", { className: "span-item", id: `span-${sp.span_id}` }, [
            el("div", { className: "span-item__head" }, [
              el("span", {}, [
                el("strong", { textContent: sp.speaker || "Speaker" }),
                " ",
                el("span", { className: "role-tag", textContent: sp.role || "OTHER" }),
                sp.confidence ? el("span", { className: "muted-text mono", textContent: ` (${sp.confidence})` }) : null,
              ]),
              el("span", { className: "mono muted-text", textContent: `${sp.span_id} · offsets ${sp.offset_start}:${sp.offset_end}` }),
            ]),
            el("div", { textContent: sp.text || "" }),
          ]))),
        ]));
      }
    } catch (err) {
      if (epoch !== state.matterEpoch || isAbortError(err)) return;
      clearNode(wrap);
      wrap.appendChild(buildErrorBox("meeting intelligence", err, loadMeetings));
    }
  }

  // ------------------------------------------------------------------
  // 6. Evaluation & Dependability
  // ------------------------------------------------------------------
  async function loadEvaluation() {
    const epoch = state.matterEpoch;
    const signal = state.matterController ? state.matterController.signal : undefined;
    const wrap = document.getElementById("evaluation-container");
    try {
      const data = await apiGet("/api/evaluation", { matter: state.matter }, signal);
      if (epoch !== state.matterEpoch) return;
      clearNode(wrap);
      if (data.status !== "connected") {
        wrap.appendChild(buildStateBox("Task 11 regression & evaluation report not connected", data.reason, "Pending Artifact", "badge--pending", "pending", data.expected_artifacts));
        return;
      }

      const r = data.report || {};
      const gate = r.release_gate || {};
      const rpv = r.reranker_pair_validation || {};
      const cm = r.claim_metrics || {};
      const dc = cm.decision_counts || {};
      const claimAccPct = cm.accuracy !== undefined ? `${(cm.accuracy * 100).toFixed(2)}%` : "N/A";
      const claimCorrectNum = (cm.accuracy !== undefined && cm.cases) ? Math.round(cm.accuracy * cm.cases) : null;

      wrap.appendChild(el("div", { className: "policy-banner policy-banner--review" }, [
        el("span", { className: "badge badge--review", textContent: gate.status || "REPORT CONNECTED" }),
        el("span", { textContent: `Critical failures: ${(gate.critical_failures || []).length} · Payment-claim accuracy: ${claimAccPct} (${cm.false_acceptances ?? "N/A"} false acceptances; ${dc["needs review"] ?? 0}/${cm.cases ?? 9} Needs Review) · Meeting Macro-F1: ${gate.meeting_public_macro_f1 ? gate.meeting_public_macro_f1.toFixed(4) : "N/A"}` }),
      ]));

      // Clear separation: Cell 48 Reranker Training Data Validation vs C01-C09 Payment Claim Verification
      wrap.appendChild(el("div", { className: "distinction-grid" }, [
        el("div", { className: "panel panel--accent-navy" }, [
          el("div", { className: "panel__eyebrow", textContent: "Training Data Quality Gate" }),
          el("h3", { className: "panel__title", textContent: "Reranker Training Data Validation — Cell 48" }),
          el("ul", { className: "distinction-list" }, [
            el("li", { textContent: "Validates the reviewed question–passage CSV used for reranker training (not payment claims)." }),
            el("li", { textContent: "Checks relevance labels, review status, reasons, exact source text, document IDs, character offsets, duplicate pairs, and train/validation family separation." }),
            el("li", { textContent: `Recorded check: ${rpv.checked_pair_rows ?? "N/A"} pair rows (${rpv.positive_pairs ?? "N/A"} pos / ${rpv.negative_pairs ?? "N/A"} neg), family overlap: ${rpv.training_validation_family_overlap === false ? "none" : String(rpv.training_validation_family_overlap)}, offsets verified: ${String(rpv.source_text_and_offsets_verified)}.` }),
            el("li", {}, [el("strong", { textContent: "Important: " }), el("span", { textContent: "Passing Cell 48 does NOT mean that the nine payment claims (C01–C09) have been verified." })]),
          ]),
        ]),
        el("div", { className: "panel panel--accent-navy" }, [
          el("div", { className: "panel__eyebrow", textContent: "Separate Evidentiary Evaluation" }),
          el("h3", { className: "panel__title", textContent: "Payment Claim Verification — C01–C09" }),
          el("ul", { className: "distinction-list" }, [
            el("li", { textContent: "A separate evaluation of nine supplied Client A claims against their cited evidence." }),
            el("li", { textContent: "Produces Supported, Unsupported, or Needs Review." }),
            el("li", { textContent: "Needs Review is an abstention state — the system cannot establish a sufficiently reliable conclusion from available evidence." }),
            el("li", {}, [el("strong", { textContent: "Important: " }), el("span", { textContent: "Needs Review must not automatically be interpreted as Unsupported, and is not counted as correct for accuracy." })]),
          ]),
        ]),
      ]));

      const grid = el("div", { className: "eval-grid" }, [
        el("div", { className: "panel" }, [
          el("h3", { className: "panel__title", textContent: "Retrieval Recall@5 (Exported Evaluation)" }),
          el("ul", { className: "kv-list" }, (r.retrieval_summary || []).map((row) => el("li", {}, [
            el("strong", { textContent: row.method }),
            el("span", { className: "mono", textContent: `Recall@5=${row.mean_recall_at_5} (n=${row.evaluated_queries})` }),
          ]))),
        ]),
        el("div", { className: "panel" }, [
          el("h3", { className: "panel__title", textContent: "Reranker A/B Comparison (MRR@5)" }),
          el("ul", { className: "kv-list" }, (r.reranker_public_summary || []).map((row) => el("li", {}, [
            el("strong", { textContent: row.method }),
            el("span", { className: "mono", textContent: `MRR@5=${Number(row.mean_mrr_at_5).toFixed(4)}` }),
          ]))),
        ]),
        el("div", { className: "panel" }, [
          el("h3", { className: "panel__title", textContent: "Payment Claim Verification Benchmark (C01–C09)" }),
          el("ul", { className: "kv-list" }, [
            [`Accuracy (denominator: ${cm.cases || 9}; Needs Review ≠ correct)`, cm.cases ? `${claimAccPct} (${claimCorrectNum} / ${cm.cases})` : "N/A"],
            ["False acceptances", cm.false_acceptances !== undefined ? String(cm.false_acceptances) : "N/A"],
            ["Supported", cm.cases ? `${dc.supported ?? 0} of ${cm.cases}` : "N/A"],
            ["Unsupported", cm.cases ? `${dc.unsupported ?? 0} of ${cm.cases}` : "N/A"],
            ["Needs Review (undecided abstention)", cm.cases ? `${dc["needs review"] ?? 0} of ${cm.cases}` : "N/A"],
          ].map(([k, v]) => el("li", {}, [el("strong", { textContent: k }), el("span", { className: "mono", textContent: v })]))),
        ]),
        el("div", { className: "panel" }, [
          el("h3", { className: "panel__title", textContent: "Kaggle Cache Benchmark (Scoped)" }),
          el("p", { className: "muted-text", textContent: r.cache_benchmark_scope_note || "" }),
          r.cache_benchmark ? el("ul", { className: "kv-list mt-12" }, [
            ["Uncached mean (Kaggle)", `${r.cache_benchmark.uncached_mean_seconds.toFixed(3)} s`],
            ["Warm disk-cache mean (Kaggle)", `${r.cache_benchmark.warm_cache_mean_seconds.toFixed(5)} s`],
            ["Top-20 rankings identical", String(r.cache_benchmark.top20_rankings_identical)],
          ].map(([k, v]) => el("li", {}, [el("strong", { textContent: k }), el("span", { className: "mono", textContent: v })]))) : null,
        ]),
      ]);
      wrap.appendChild(grid);

      const gpa = r.graph_path_audit || {};
      if (gpa.status) {
        wrap.appendChild(el("div", { className: "panel mt-16" }, [
          el("h3", { className: "panel__title", textContent: "Knowledge Graph Path Audit (Task 5 / Task 11)" }),
          el("ul", { className: "kv-list" }, [
            ["Status", gpa.status],
            ["Query-seeded path found", String(Boolean(gpa.query_seeded_path_found))],
            ["Query ID", gpa.query_id || "N/A"],
            ["Verified Path", Array.isArray(gpa.verified_path) ? gpa.verified_path.join(" → ") : "None"],
            ["Verified Edges", String(gpa.verified_edge_count ?? 0)],
          ].map(([k, v]) => el("li", {}, [el("strong", { textContent: k }), el("span", { className: "mono", textContent: v })]))),
        ]));
      }

      if (Array.isArray(r.meeting_finetuned_per_class) && r.meeting_finetuned_per_class.length) {
        wrap.appendChild(el("details", { className: "disclosure" }, [
          el("summary", { textContent: "Meeting classifier per-class metrics (public_eval, fine-tuned)" }),
          el("div", { className: "disclosure__body" }, [
            el("div", { className: "table-wrap" }, [
              el("table", { className: "data-table" }, [
                el("thead", {}, [el("tr", {}, Object.keys(r.meeting_finetuned_per_class[0]).map((h) => el("th", { textContent: h })))]),
                el("tbody", {}, r.meeting_finetuned_per_class.map((row) => el("tr", {}, Object.values(row).map((v) => el("td", { className: "mono", textContent: String(v) }))))),
              ]),
            ]),
          ]),
        ]));
      }

      wrap.appendChild(el("details", { className: "disclosure" }, [
        el("summary", { textContent: "Manual review items & package validation notes" }),
        el("div", { className: "disclosure__body" }, [
          el("ul", { className: "kv-list" }, [
            ...(gate.manual_review_items || []).map((m) => el("li", {}, [el("span", { textContent: m })])),
            el("li", {}, [el("strong", { textContent: "Deployment bundle version" }), el("span", { className: "mono", textContent: String((r.package_validation || {}).package_version || (r.artifact_manifest_summary || {}).bundle_version || "1.0.0") })]),
            el("li", {}, [el("strong", { textContent: "Audited runtime paths (present & non-empty)" }), el("span", { className: "mono", textContent: `${(r.package_validation || {}).audited_backend_paths_found ?? "N/A"} / ${(r.package_validation || {}).audited_backend_paths_expected ?? "N/A"}` })]),
            el("li", {}, [el("strong", { textContent: "Artifact manifest present" }), el("span", { className: "mono", textContent: `${Boolean((r.artifact_manifest_summary || {}).present)} (${(r.artifact_manifest_summary || {}).file_count ?? 0} files)` })]),
            el("li", {}, [el("strong", { textContent: "Original Task 12 freeze report found" }), el("span", { className: "mono", textContent: String(Boolean((r.package_validation || {}).original_task12_freeze_report_found || (r.artifact_manifest_summary || {}).present)) })]),
          ]),
        ]),
      ]));
    } catch (err) {
      if (epoch !== state.matterEpoch || isAbortError(err)) return;
      clearNode(wrap);
      wrap.appendChild(buildErrorBox("evaluation report", err, loadEvaluation));
    }
  }

  // ------------------------------------------------------------------
  // 7. Sources & Audit Trail
  // ------------------------------------------------------------------
  async function loadSources() {
    const epoch = state.matterEpoch;
    const signal = state.matterController ? state.matterController.signal : undefined;
    const wrap = document.getElementById("sources-container");
    const auditBody = document.getElementById("audit-tbody");
    try {
      const data = await apiGet("/api/sources", { matter: state.matter, q: document.getElementById("src-search").value.trim(), offset: state.sourcesOffset, limit: state.sourcesLimit }, signal);
      if (epoch !== state.matterEpoch) return;
      clearNode(wrap);
      if (data.status !== "connected") {
        wrap.appendChild(buildStateBox("Task 9 unified evidence registry not connected", data.reason, "Pending Artifact", "badge--pending", "pending", data.expected_artifacts));
      } else if (!data.sources.length) {
        wrap.appendChild(buildStateBox("No authorized sources matched", "Try another search query.", "0 matches", "badge--info", ""));
      } else {
        wrap.appendChild(el("div", { className: "table-wrap" }, [
          el("table", { className: "data-table" }, [
            el("thead", {}, [el("tr", {}, ["Evidence / Source ID", "Matter", "Document", "Version", "Locator", "Inspect"].map((h) => el("th", { textContent: h })))]),
            el("tbody", {}, data.sources.map((s) => el("tr", {}, [
              el("td", { className: "mono", textContent: s.source_id || "N/A" }),
              el("td", { className: "mono", textContent: s.matter_id || "public" }),
              el("td", { className: "mono", textContent: s.document_id || "N/A" }),
              el("td", { className: "mono", textContent: s.version_id || "N/A" }),
              el("td", { textContent: s.locator || "N/A" }),
              el("td", {}, [el("button", { type: "button", className: "btn btn--secondary btn--sm", textContent: "Open", onClick: () => resolveAndShowSource(s.source_id, s.version_id) })]),
            ]))),
          ]),
        ]));
        wrap.appendChild(el("div", { className: "pagination-row" }, [
          el("span", { textContent: `Showing ${data.offset + 1}–${Math.min(data.offset + data.sources.length, data.total)} of ${data.total.toLocaleString()}` }),
          el("div", { className: "flex-gap-8" }, [
            el("button", { type: "button", className: "btn btn--secondary btn--sm", disabled: data.offset <= 0, textContent: "Previous", onClick: () => { state.sourcesOffset = Math.max(0, state.sourcesOffset - state.sourcesLimit); loadSources(); } }),
            el("button", { type: "button", className: "btn btn--secondary btn--sm", disabled: data.offset + data.sources.length >= data.total, textContent: "Next", onClick: () => { state.sourcesOffset += state.sourcesLimit; loadSources(); } }),
          ]),
        ]));
      }
      clearNode(auditBody);
      const rows = data.audit_log || [];
      if (!rows.length) auditBody.appendChild(el("tr", {}, [el("td", { colSpan: "5", className: "muted-text", textContent: "No scoped audit events recorded yet." })]));
      else rows.forEach((entry) => auditBody.appendChild(el("tr", {}, [
        el("td", { className: "mono", textContent: entry.timestamp }),
        el("td", { className: "mono", textContent: entry.matter_id }),
        el("td", { textContent: entry.action }),
        el("td", { className: "mono", textContent: entry.target }),
        el("td", { textContent: entry.detail }),
      ])));
    } catch (err) {
      if (epoch !== state.matterEpoch || isAbortError(err)) return;
      clearNode(wrap);
      wrap.appendChild(buildErrorBox("evidence registry", err, loadSources));
    }
  }

  async function exportAuditJson() {
    showSourceFeedback("Preparing scoped audit export…");
    try {
      const res = await fetch(`${API_BASE}/api/export/audit?matter=${encodeURIComponent(state.matter)}`);
      if (!res.ok) throw new Error(`Export failed (${res.status})`);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `vaidh_audit_${state.matter}.json`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);
      showSourceFeedback(`Exported scoped audit JSON for ${state.matter}.`, "ok");
    } catch (err) {
      showSourceFeedback(`Export failed: ${err.message}`, "error");
    }
  }

  async function loadWorkspaceData() {
    if (!state.matterController) state.matterController = new AbortController();
    await Promise.allSettled([loadOverview(), loadDocuments(), loadEvidence(), loadMeetings(), loadEvaluation(), loadSources()]);
  }

  function initScrollSpy() {
    // Sections are now presented as focused individual pages inside the Workspace.
  }

  async function runInlineJevTriage() {
    const sel = document.getElementById("jev-doc-select");
    const out = document.getElementById("jev-triage-output");
    clearNode(out);
    if (!sel.value) {
      out.appendChild(buildStateBox("Select a document first", "Choose an authorized document from the dropdown to run triage.", "Input needed", "badge--review", ""));
      return;
    }
    const parts = sel.value.split("::");
    const docId = parts[0];
    const ver = parts[1] || "";
    out.appendChild(el("p", { className: "muted-text", textContent: "Running Decision Intelligence triage…" }));
    try {
      const res = await apiGet("/api/decision/evaluate", { matter: state.matter, document_id: docId, version: ver });
      const ens = res.ensemble || {};
      clearNode(out);
      out.appendChild(el("div", { className: "notice-item notice-item--info mt-12" }, [
        el("strong", { textContent: `${ens.status || "Unknown"} · Route: ${ens.processing_route || "N/A"}` }),
        el("span", { textContent: `Family: ${ens.document_family || "N/A"} · Mode: ${res.mode} · Priority score: ${ens.review_priority_score} · Confidence: ${ens.confidence} · Human review required: ${ens.human_review_required ? "Yes" : "No"}` }),
        el("div", { className: "muted-text mt-12", textContent: ens.rationale || "" }),
      ]));
    } catch (err) {
      clearNode(out);
      out.appendChild(buildErrorBox("Decision Intelligence triage", err, runInlineJevTriage));
    }
  }

  async function runGroqExplanation() {
    const qInput = document.getElementById("groq-query-input");
    const researchInput = document.getElementById("research-query");
    const query = (qInput.value || researchInput.value || "").trim();
    const out = document.getElementById("groq-explain-output");
    clearNode(out);
    if (!query) {
      out.appendChild(buildStateBox("Enter a question first", "Type a question here or run a query in Legal Research above (e.g., Q04 or Q10).", "Input needed", "badge--review", ""));
      return;
    }
    qInput.value = query;
    out.appendChild(el("p", { className: "muted-text", textContent: "Generating citation-locked explanation from authorized passages…" }));
    try {
      const res = await apiGet("/api/explain", { matter: state.matter, q: query });
      clearNode(out);
      if (res.status === "ok" && res.explanation) {
        const panel = el("div", { className: "notice-item notice-item--info mt-12" }, [
          el("strong", { textContent: `Groq Grounded Summary (${res.model || "LLM"})` }),
          el("div", { className: "passage-block", textContent: res.explanation }),
        ]);
        if (Array.isArray(res.allowed_source_ids) && res.allowed_source_ids.length) {
          panel.appendChild(el("div", { className: "entity-chips mt-12" }, res.allowed_source_ids.map((sid) =>
            el("button", { type: "button", className: "chip-btn", textContent: sid, onClick: () => resolveAndShowSource(sid) })
          )));
        }
        out.appendChild(panel);
      } else {
        const notConfigured = res.groq_status && res.groq_status.configured === false;
        const fallbackMsg = notConfigured
          ? "Add GROQ_API_KEY in backend environment to enable optional Groq summaries."
          : "Groq returned an empty response for this question. Please retry or ask a shorter, more specific question.";
        out.appendChild(buildStateBox(
          res.status === "abstained" ? "Evidence-based abstention" : "Groq explanation unavailable",
          res.reason || res.explanation || fallbackMsg,
          res.status === "abstained" ? "Abstained" : "Optional",
          "badge--review",
          "pending"
        ));
      }
    } catch (err) {
      clearNode(out);
      out.appendChild(buildErrorBox("Groq explanation", err, runGroqExplanation));
    }
  }

  function bindEvents() {
    document.querySelectorAll('[data-action="enter-workspace"]').forEach((btn) => btn.addEventListener("click", () => showPage("workspace", "overview")));
    document.querySelectorAll('[data-action="back-welcome"]').forEach((btn) => btn.addEventListener("click", () => showPage("welcome")));
    document.querySelectorAll(".anchor-link").forEach((link) => {
      link.addEventListener("click", (e) => {
        const secId = link.dataset.section;
        if (!secId) return;
        e.preventDefault();
        showWorkspaceSection(secId);
      });
    });
    window.addEventListener("hashchange", () => {
      const r = parseRouteFromLocation();
      showPage(r.page, r.section, { updateHash: false, skipReload: r.page === "workspace" && state.page === "workspace" });
    });
    window.addEventListener("popstate", () => {
      const r = parseRouteFromLocation();
      showPage(r.page, r.section, { updateHash: false, skipReload: r.page === "workspace" && state.page === "workspace" });
    });
    document.getElementById("matter-selector").addEventListener("change", (e) => {
      state.matter = e.target.value;
      clearMatterSpecificUI();
      announce(`Switched active matter to ${e.target.options[e.target.selectedIndex].text}. Cleared previous client-specific state.`);
      loadWorkspaceData();
    });
    document.getElementById("doc-filter-apply").addEventListener("click", loadDocuments);
    document.getElementById("doc-filter-reset").addEventListener("click", () => {
      ["doc-filter-q", "doc-filter-type", "doc-filter-lang", "doc-filter-version"].forEach((id) => { document.getElementById(id).value = ""; });
      loadDocuments();
    });
    document.getElementById("doc-filter-q").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); loadDocuments(); } });
    ["doc-filter-type", "doc-filter-lang", "doc-filter-version"].forEach((id) => document.getElementById(id).addEventListener("change", loadDocuments));
    document.getElementById("research-form").addEventListener("submit", executeResearch);
    document.querySelectorAll(".chip-btn").forEach((btn) => btn.addEventListener("click", () => {
      document.getElementById("research-query").value = btn.dataset.query || "";
      executeResearch();
    }));
    document.getElementById("ev-version-select").addEventListener("change", loadEvidence);
    document.getElementById("jev-run-btn").addEventListener("click", runInlineJevTriage);
    document.getElementById("groq-explain-btn").addEventListener("click", runGroqExplanation);
    document.getElementById("groq-query-input").addEventListener("keydown", (e) => {
      if (e.key === "Enter") { e.preventDefault(); runGroqExplanation(); }
    });
    document.getElementById("src-search-btn").addEventListener("click", () => { state.sourcesOffset = 0; loadSources(); });
    document.getElementById("src-search").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); state.sourcesOffset = 0; loadSources(); } });
    document.getElementById("src-resolve-btn").addEventListener("click", () => resolveAndShowSource(document.getElementById("src-resolve-id").value));
    document.getElementById("src-resolve-id").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); resolveAndShowSource(document.getElementById("src-resolve-id").value); } });
    document.getElementById("src-export-btn").addEventListener("click", exportAuditJson);
    document.getElementById("drawer-close").addEventListener("click", closeDrawer);
    document.getElementById("drawer-backdrop").addEventListener("click", closeDrawer);
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !document.getElementById("detail-drawer").hidden) closeDrawer();
      else trapDrawerFocus(e);
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    bindEvents();
    initSectionPagers();
    initScrollSpy();
    loadSystemStatus();
    const initial = parseRouteFromLocation();
    if (initial.page === "workspace") showPage("workspace", initial.section, { updateHash: false, instant: true });
  });
})();
