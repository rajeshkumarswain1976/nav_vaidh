/* VAIDH Two-Page Legal Intelligence Frontend Controller
 *
 * Strict architecture:
 * - Exactly TWO main pages: Welcome (`#welcome`) and Workspace (`#workspace`).
 * - Seven ordered sections inside the single continuous scrollable Workspace.
 * - URL hash routing supports direct access (`/#overview`, `/#research`, etc.),
 *   refresh persistence, and browser Back/Forward navigation.
 * - Switching matters increments `matterEpoch`, aborts in-flight requests,
 *   clears all client-specific UI state, and reloads strictly from backend APIs.
 * - Zero inline styles (compatible with strict CSP `style-src 'self'`).
 * - Never fabricates results, scores, citations, or legal holdings.
 */

(function () {
  "use strict";

  const WORKSPACE_SECTIONS = [
    "overview",
    "documents",
    "research",
    "evidence",
    "meetings",
    "evaluation",
    "sources",
  ];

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

  // Safe DOM helpers (zero innerHTML with untrusted data, zero inline styles)
  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    if (attrs) {
      Object.entries(attrs).forEach(([k, v]) => {
        if (v === null || v === undefined || v === false) return;
        if (k === "className") {
          node.className = v;
        } else if (k === "textContent") {
          node.textContent = v;
        } else if (k.startsWith("on") && typeof v === "function") {
          node.addEventListener(k.slice(2).toLowerCase(), v);
        } else {
          node.setAttribute(k, v === true ? "" : String(v));
        }
      });
    }
    if (children) {
      const list = Array.isArray(children) ? children : [children];
      list.forEach((child) => {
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
        if (v !== undefined && v !== null && String(v) !== "") {
          qs.set(k, String(v));
        }
      });
    }
    const url = qs.toString() ? `${path}?${qs.toString()}` : path;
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

  function isAbortError(err) {
    return Boolean(err && err.name === "AbortError");
  }

  function buildStateBox(title, detail, badgeText, badgeClass, variant, expectedList) {
    const box = el("div", {
      className: `state-box ${variant ? "state-box--" + variant : ""}`,
    });
    const head = el("p", { className: "state-box__title" }, [
      badgeText ? el("span", { className: `badge ${badgeClass || "badge--pending"}`, textContent: badgeText }) : null,
      el("span", { textContent: title }),
    ]);
    box.appendChild(head);
    if (detail) {
      box.appendChild(el("p", { className: "state-box__detail", textContent: detail }));
    }
    if (expectedList && expectedList.length) {
      const ul = el("ul", { className: "state-box__meta" });
      ul.appendChild(el("li", { textContent: "Expected artifact candidates:" }));
      expectedList.forEach((item) => ul.appendChild(el("li", { textContent: item })));
      box.appendChild(ul);
    }
    return box;
  }

  function buildErrorBox(sectionLabel, err, retryFn) {
    const box = buildStateBox(
      `Unable to load ${sectionLabel}`,
      err ? err.message : "Network or server error occurred.",
      "Error",
      "badge--unsupported",
      ""
    );
    if (typeof retryFn === "function") {
      box.appendChild(
        el("div", { className: "mt-12" }, [
          el("button", { type: "button", className: "btn btn--secondary btn--sm", textContent: "Retry", onClick: retryFn }),
        ])
      );
    }
    return box;
  }

  function outcomeBadgeClass(outcome) {
    const lower = String(outcome || "").toLowerCase();
    if (lower === "supported") return "badge--supported";
    if (lower === "unsupported") return "badge--unsupported";
    return "badge--review";
  }

  function setActiveAnchor(sectionId) {
    document.querySelectorAll(".anchor-link").forEach((a) => {
      const active = a.dataset.section === sectionId;
      a.classList.toggle("is-active", active);
      if (active) {
        a.setAttribute("aria-current", "true");
      } else {
        a.removeAttribute("aria-current");
      }
    });
  }

  // ------------------------------------------------------------------
  // Drawer (Document Preview & Source Resolver) with Focus Trap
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
    if (lastFocusedElement && typeof lastFocusedElement.focus === "function") {
      lastFocusedElement.focus();
    }
  }

  function trapDrawerFocus(e) {
    const drawer = document.getElementById("detail-drawer");
    if (drawer.hidden || e.key !== "Tab") return;
    const focusables = Array.from(
      drawer.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])')
    );
    if (!focusables.length) return;
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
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
      const data = await apiGet("/api/resolve-source", {
        matter: state.matter,
        source_id: cleanId,
        version: versionId || "",
      });
      if (epoch !== state.matterEpoch) return;
      const frag = document.createDocumentFragment();
      if (data.status === "unavailable") {
        frag.appendChild(
          buildStateBox(
            "Source resolver unavailable",
            data.reason || "Evidence registry artifact is not connected.",
            "Unavailable",
            "badge--pending",
            "pending"
          )
        );
      } else if (data.status === "not_found" || !data.source) {
        frag.appendChild(
          buildStateBox(
            "Source not found",
            `No authorized record matched source ID '${cleanId}'.`,
            "Not found",
            "badge--review",
            ""
          )
        );
      } else {
        const s = data.source;
        if (s.newer_version_notice) {
          frag.appendChild(
            el("div", { className: "policy-banner policy-banner--review" }, [
              el("span", { className: "badge badge--review", textContent: "Historical Version" }),
              el("span", { textContent: s.newer_version_notice }),
            ])
          );
        }
        const meta = el("ul", { className: "kv-list" }, [
          ["Source ID", s.source_id || s.id || "Not stated"],
          ["Matter / Scope", s.matter_id || s.matter || s.visibility || "Not stated"],
          ["Document ID", s.document_id || "Not stated"],
          ["Version ID", s.version_id || s.version || "Not stated"],
          ["Page / Span Locator", s.locator || s.page || s.span || "Not stated"],
          ["Offsets", s.offsets !== undefined ? JSON.stringify(s.offsets) : "Not stated"],
        ].map(([k, v]) => el("li", {}, [el("strong", { textContent: k }), el("span", { className: "mono", textContent: String(v) })])));
        frag.appendChild(meta);
        frag.appendChild(
          el("div", {
            className: "passage-block",
            textContent: s.text || s.passage || "No source text stored in record.",
          })
        );
      }
      openDrawer("Citation Resolver", cleanId, frag);
    } catch (err) {
      if (epoch !== state.matterEpoch || isAbortError(err)) return;
      const box = buildStateBox(
        err.status === 403 ? "Access denied by matter isolation" : "Resolution error",
        err.message,
        err.status === 403 ? "403 Forbidden" : "Error",
        "badge--unsupported",
        ""
      );
      openDrawer("Citation Resolver", cleanId, box);
    }
  }

  async function previewDocument(docId, versionId) {
    const epoch = state.matterEpoch;
    try {
      const data = await apiGet(`/api/documents/${encodeURIComponent(docId)}`, {
        matter: state.matter,
        version: versionId || "",
      });
      if (epoch !== state.matterEpoch) return;
      const frag = document.createDocumentFragment();
      if (data.status !== "connected" || !data.document) {
        frag.appendChild(
          buildStateBox("Document preview unavailable", data.reason || "Document not found.", "Unavailable", "badge--pending", "pending")
        );
      } else {
        const d = data.document;
        if (d.newer_version_notice) {
          frag.appendChild(
            el("div", { className: "policy-banner policy-banner--review" }, [
              el("span", { className: "badge badge--review", textContent: "Historical v1" }),
              el("span", { textContent: d.newer_version_notice }),
            ])
          );
        }
        if (d.review_notice) {
          frag.appendChild(
            el("div", { className: "policy-banner policy-banner--review" }, [
              el("span", { className: "badge badge--review", textContent: "Review required" }),
              el("span", { textContent: d.review_notice }),
            ])
          );
        }
        const meta = el("ul", { className: "kv-list" }, [
          ["Filename", d.filename || d.title || docId],
          ["Matter", d.matter_id || d.matter || "Not stated"],
          ["Type", d.doc_type || d.type || "Not stated"],
          ["Language", d.language || "Not stated"],
          ["Version", d.version_id || d.version || "Not stated"],
          ["Status", d.processing_status || d.status || "Not stated"],
          ["Duplicate Aliases", Array.isArray(d.aliases) ? d.aliases.join(", ") || "None" : "Not stated"],
          ["NER Entities", Array.isArray(d.entities) ? `${d.entities.length} recorded` : "Not available"],
        ].map(([k, v]) => el("li", {}, [el("strong", { textContent: k }), el("span", { textContent: String(v) })])));
        frag.appendChild(meta);
        if (Array.isArray(d.pages) && d.pages.length) {
          d.pages.forEach((p, idx) => {
            frag.appendChild(el("h4", { className: "serif-h3 mt-16", textContent: `Page ${p.page_number || idx + 1}` }));
            frag.appendChild(el("div", { className: "passage-block", textContent: p.text || "No extracted text." }));
          });
        } else if (d.text || d.extracted_text) {
          frag.appendChild(el("div", { className: "passage-block", textContent: d.text || d.extracted_text }));
        } else {
          frag.appendChild(el("p", { className: "muted-text mt-12", textContent: "No page-level extracted text attached to this record." }));
        }
      }
      openDrawer("Document Preview", docId, frag);
    } catch (err) {
      if (epoch !== state.matterEpoch || isAbortError(err)) return;
      openDrawer(
        "Document Preview",
        docId,
        buildStateBox(err.status === 403 ? "Access denied" : "Error", err.message, "Blocked", "badge--unsupported", "")
      );
    }
  }

  // ------------------------------------------------------------------
  // Two-page switching + URL hash routing
  // ------------------------------------------------------------------
  function parseRouteFromLocation() {
    const hash = (window.location.hash || "").replace(/^#/, "").trim().toLowerCase();
    const path = (window.location.pathname || "/").toLowerCase();
    if (WORKSPACE_SECTIONS.includes(hash)) {
      return { page: "workspace", section: hash };
    }
    if (hash === "workspace" || path === "/workspace") {
      return { page: "workspace", section: "overview" };
    }
    return { page: "welcome", section: null };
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
      setActiveAnchor(section);

      if (updateHash && window.location.hash !== `#${section}`) {
        window.history.pushState({ page: "workspace", section }, "", `#${section}`);
      }

      window.requestAnimationFrame(() => {
        const sec = document.getElementById(section);
        if (sec) {
          sec.scrollIntoView({ behavior: opts.instant ? "auto" : "smooth" });
        } else {
          window.scrollTo({ top: 0, behavior: "auto" });
        }
      });

      if (!opts.skipReload) {
        loadWorkspaceData();
      }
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

  // Abort stale requests and wipe client-specific UI before switching matter
  function clearMatterSpecificUI() {
    state.matterEpoch += 1;
    if (state.matterController) state.matterController.abort();
    if (state.researchController) state.researchController.abort();
    state.matterController = new AbortController();

    closeDrawer();
    showSourceFeedback("");
    document.getElementById("doc-filter-q").value = "";
    document.getElementById("doc-filter-type").value = "";
    document.getElementById("doc-filter-lang").value = "";
    document.getElementById("doc-filter-version").value = "";
    document.getElementById("research-query").value = "";
    document.getElementById("src-search").value = "";
    document.getElementById("src-resolve-id").value = "";
    document.getElementById("ev-version-select").value = "v2";
    state.evVersion = "v2";
    state.sourcesOffset = 0;

    const resBox = document.getElementById("research-results");
    clearNode(resBox);
    resBox.appendChild(
      buildStateBox(
        "Matter scope switched — previous research results cleared",
        "Submit a query to retrieve evidence authorized strictly for the newly selected matter.",
        "Scope cleared",
        "badge--info",
        ""
      )
    );

    ["ov-public-docs", "ov-public-sources", "ov-private-docs", "ov-private-sources"].forEach((id) => {
      document.getElementById(id).textContent = "—";
    });
    clearNode(document.getElementById("documents-tbody"));
    clearNode(document.getElementById("audit-tbody"));
  }

  // ------------------------------------------------------------------
  // System status & artifact manifest
  // ------------------------------------------------------------------
  async function loadSystemStatus() {
    try {
      const data = await apiGet("/api/status");
      state.systemStatus = data;
      const connected = data.artifact_status.connected_count;
      const total = data.artifact_status.total_expected;
      const isLive = connected > 0;

      const welcomePill = document.getElementById("welcome-artifact-pill");
      welcomePill.textContent = isLive
        ? `${connected}/${total} backend artifacts connected`
        : "Awaiting backend handoff artifacts (0 fabricated records)";

      const wsBadge = document.getElementById("ws-artifact-badge");
      wsBadge.textContent = isLive ? `Artifacts: ${connected}/${total}` : `Artifacts: ${connected}/${total} connected`;
      wsBadge.className = `status-pill ${isLive ? "status-pill--connected" : "status-pill--pending"}`;

      document.getElementById("artifact-root-summary").textContent =
        `Artifact root: ${data.artifact_status.artifact_root_label} · Mode: ${data.artifact_status.mode}. ` +
        (data.artifact_status.warnings.join(" ") || "");

      const tbody = document.getElementById("artifact-manifest-body");
      clearNode(tbody);
      data.artifact_status.artifacts.forEach((a) => {
        tbody.appendChild(
          el("tr", {}, [
            el("td", {}, [el("strong", { textContent: a.label }), el("div", { className: "muted-text", textContent: a.required_for })]),
            el("td", { textContent: a.category }),
            el("td", {}, [el("span", { className: `badge badge--${a.status}`, textContent: a.status })]),
            el("td", {
              className: "mono",
              textContent: a.relative_path || a.expected_candidates.slice(0, 2).join(", "),
            }),
          ])
        );
      });

      document.getElementById("hindi-ocr-banner").hidden = Boolean(data.hindi_contract_act_page_2_accepted);
    } catch (err) {
      document.getElementById("welcome-artifact-pill").textContent = "Backend status check failed";
      const wsBadge = document.getElementById("ws-artifact-badge");
      wsBadge.textContent = "Backend unreachable";
      wsBadge.className = "status-pill";
    }
  }

  // ------------------------------------------------------------------
  // Section 1: Workspace Overview
  // ------------------------------------------------------------------
  async function loadOverview() {
    const epoch = state.matterEpoch;
    const signal = state.matterController ? state.matterController.signal : undefined;
    try {
      const data = await apiGet("/api/overview", { matter: state.matter }, signal);
      if (epoch !== state.matterEpoch) return;
      document.getElementById("overview-matter-desc").textContent = data.matter_description;
      document.getElementById("ov-selected-label").textContent = data.matter_label;

      document.getElementById("ov-public-docs").textContent =
        data.shared_corpus.document_count !== null ? String(data.shared_corpus.document_count) : "Not connected";
      document.getElementById("ov-public-sources").textContent =
        data.shared_corpus.source_count !== null ? String(data.shared_corpus.source_count) : "Not connected";

      document.getElementById("ov-private-docs").textContent =
        data.selected_matter.is_public_only
          ? "Excluded"
          : (data.selected_matter.private_document_count !== null ? String(data.selected_matter.private_document_count) : "Not connected");
      document.getElementById("ov-private-sources").textContent =
        data.selected_matter.authorized_source_count !== null
          ? String(data.selected_matter.authorized_source_count)
          : "Not connected";

      const notices = document.getElementById("ov-notices");
      clearNode(notices);
      if (!data.manual_review_notices.length) {
        notices.appendChild(el("p", { className: "muted-text", textContent: "No open manual-review notices." }));
      } else {
        data.manual_review_notices.forEach((n) => {
          notices.appendChild(
            el("div", { className: `notice-item notice-item--${n.severity}` }, [
              el("strong", { textContent: n.title }),
              el("span", { textContent: n.detail }),
            ])
          );
        });
      }

      const act = document.getElementById("ov-activity");
      clearNode(act);
      if (!data.recent_activity.length) {
        act.appendChild(el("li", { className: "muted-text", textContent: "No scoped activity yet." }));
      } else {
        data.recent_activity.forEach((item) => {
          act.appendChild(
            el("li", {}, [
              el("span", { textContent: `${item.action} · ${item.target}` }),
              el("span", { className: "activity-meta", textContent: item.timestamp.replace("T", " ").replace("Z", "") }),
            ])
          );
        });
      }
    } catch (err) {
      if (epoch !== state.matterEpoch || isAbortError(err)) return;
      const notices = document.getElementById("ov-notices");
      clearNode(notices);
      notices.appendChild(buildErrorBox("workspace overview", err, loadOverview));
    }
  }

  // ------------------------------------------------------------------
  // Section 2: Document Intelligence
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
        stateEl.appendChild(
          buildStateBox(
            "Document corpus not connected",
            data.reason,
            "Pending Artifact",
            "badge--pending",
            "pending",
            data.expected_artifacts
          )
        );
        return;
      }

      if (!data.documents.length) {
        tableWrap.hidden = true;
        stateEl.hidden = false;
        stateEl.appendChild(
          buildStateBox(
            "No matching authorized documents",
            "Use Reset or adjust filters / matter scope.",
            "0 matches",
            "badge--info",
            ""
          )
        );
        return;
      }

      stateEl.hidden = true;
      tableWrap.hidden = false;
      data.documents.forEach((doc) => {
        const docId = doc.document_id || doc.id || "";
        const ver = doc.version_id || doc.version || "";
        const statusText = doc.page_2_review_status || doc.processing_status || doc.status || "Indexed";
        const badgeCls = statusText.toLowerCase().includes("review") ? "badge--review" : "badge--supported";
        tbody.appendChild(
          el("tr", {}, [
            el("td", {}, [
              el("strong", { textContent: doc.filename || doc.title || docId }),
              doc.newer_version_notice
                ? el("div", { className: "muted-text", textContent: doc.newer_version_notice })
                : null,
            ]),
            el("td", { className: "mono", textContent: doc.matter_id || doc.matter || "public" }),
            el("td", { textContent: doc.doc_type || doc.type || "Not stated" }),
            el("td", { textContent: doc.language || "Not stated" }),
            el("td", { className: "mono", textContent: ver || "Not stated" }),
            el("td", {}, [el("span", { className: `badge ${badgeCls}`, textContent: statusText })]),
            el("td", {}, [
              el("button", {
                type: "button",
                className: "btn btn--secondary btn--sm",
                textContent: "Preview",
                onClick: () => previewDocument(docId, ver),
              }),
            ]),
          ])
        );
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
  // Section 3: Legal Research
  // ------------------------------------------------------------------
  async function executeResearch(e) {
    if (e) e.preventDefault();
    const query = document.getElementById("research-query").value.trim();
    const box = document.getElementById("research-results");
    if (state.researchController) state.researchController.abort();
    state.researchController = new AbortController();
    const epoch = state.matterEpoch;

    clearNode(box);
    box.appendChild(el("div", { className: "state-box", textContent: "Querying authorized scope…" }));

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
      const badgeText = data.abstained ? "Abstained" : "Evidence Retrieved";
      const badgeCls = data.abstained ? "badge--review" : "badge--supported";
      box.appendChild(
        buildStateBox(
          data.abstained ? "Evidence-based abstention" : "Retrieved evidence summary",
          data.response_summary,
          badgeText,
          badgeCls,
          data.abstained ? "pending" : ""
        )
      );

      if (data.supporting_evidence && data.supporting_evidence.length) {
        box.appendChild(el("h3", { className: "serif-h3 mt-20", textContent: "Supporting evidence" }));
        data.supporting_evidence.forEach((ev) => box.appendChild(renderEvidenceCard(ev)));
      }

      if (data.opposing_or_limiting_evidence && data.opposing_or_limiting_evidence.length) {
        box.appendChild(el("h3", { className: "serif-h3 mt-20", textContent: "Opposing / limiting evidence" }));
        data.opposing_or_limiting_evidence.forEach((ev) => box.appendChild(renderEvidenceCard(ev)));
      }

      if ((data.missing_information && data.missing_information.length) || (data.limitations && data.limitations.length)) {
        const missingWrap = el("div", { className: "panel mt-16" }, [
          el("h4", { className: "panel__title", textContent: "Missing information & limitations" }),
          el("ul", { className: "kv-list" }, [
            ...(data.missing_information || []).map((m) => el("li", {}, [el("span", { textContent: m })])),
            ...(data.limitations || []).map((m) => el("li", {}, [el("span", { className: "muted-text", textContent: m })])),
          ]),
        ]);
        box.appendChild(missingWrap);
      }

      if (data.graph && data.graph.requested) {
        const graphPanel = el("div", { className: "panel mt-12" }, [
          el("h4", { className: "panel__title", textContent: "Source-backed graph expansion" }),
          el("p", { className: "muted-text", textContent: data.graph.message }),
        ]);
        if (Array.isArray(data.graph.edges) && data.graph.edges.length) {
          graphPanel.appendChild(
            el("ul", { className: "kv-list mt-12" }, data.graph.edges.map((edge) =>
              el("li", {}, [
                el("span", { textContent: `${edge.source || edge.from || "?"} → ${edge.relation || "related"} → ${edge.target || edge.to || "?"}` }),
                el("span", { className: "mono", textContent: edge.source_id || "verified" }),
              ])
            ))
          );
        }
        box.appendChild(graphPanel);
      }

      const diag = el("details", { className: "disclosure" }, [
        el("summary", { textContent: "Retrieval diagnostics (BM25, dense, RRF, reranker, graph)" }),
        el("div", { className: "disclosure__body" }, [
          el("ul", { className: "kv-list" }, Object.entries(data.diagnostics || {}).map(([k, v]) =>
            el("li", {}, [el("strong", { textContent: k }), el("span", { className: "mono", textContent: String(v) })])
          )),
        ]),
      ]);
      box.appendChild(diag);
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
        ev.score !== undefined
          ? el("span", { className: "badge badge--info", textContent: `#${ev.rank || "?"} · ${ev.score_label || "score"}: ${ev.score}` })
          : null,
      ]),
      el("div", { className: "evidence-card__meta" }, [
        el("span", { textContent: `source_id=${srcId || "N/A"}` }),
        el("span", { textContent: `matter=${ev.matter_id || "public"}` }),
        el("span", { textContent: `doc=${ev.document_id || "N/A"}` }),
        el("span", { textContent: `ver=${verId || "N/A"}` }),
        el("span", { textContent: `loc=${ev.locator || ev.page || "N/A"}` }),
      ]),
      el("p", { className: "evidence-card__passage", textContent: ev.passage || ev.text || "" }),
      srcId
        ? el("button", {
            type: "button",
            className: "btn btn--secondary btn--sm",
            textContent: "Open original source",
            onClick: () => resolveAndShowSource(srcId, verId),
          })
        : null,
    ]);
  }

  // ------------------------------------------------------------------
  // Section 4: Evidence Review & Claim Verification
  // ------------------------------------------------------------------
  async function loadEvidence() {
    const epoch = state.matterEpoch;
    const signal = state.matterController ? state.matterController.signal : undefined;
    const verSelect = document.getElementById("ev-version-select");
    const payWrap = document.getElementById("ev-payments-container");
    const claimsWrap = document.getElementById("ev-claims-container");
    const requestedVersion = state.matter === "client_a" ? (verSelect.value || "v2") : "";

    try {
      const data = await apiGet("/api/evidence", {
        matter: state.matter,
        version: requestedVersion,
      }, signal);
      if (epoch !== state.matterEpoch) return;

      verSelect.disabled = state.matter !== "client_a";
      const noticeEl = document.getElementById("ev-version-notice");
      if (data.newer_version_notice) {
        noticeEl.hidden = false;
        noticeEl.textContent = data.newer_version_notice;
      } else {
        noticeEl.hidden = true;
        noticeEl.textContent = "";
      }

      clearNode(payWrap);
      if (!data.payment_comparison || !data.payment_comparison.available) {
        payWrap.appendChild(
          buildStateBox(
            "Payment comparison artifact not connected",
            `${data.reason || ""} Missing petition payment date rule: ${data.claim_policy.missing_date_rule}`,
            "Pending Artifact",
            "badge--pending",
            "pending",
            data.expected_artifacts
          )
        );
      } else {
        payWrap.appendChild(
          el("div", { className: "table-wrap" }, [
            el("table", { className: "data-table" }, [
              el("thead", {}, [
                el("tr", {}, ["Document", "Version", "Amount", "Payment Date", "Status", "Citation"].map((h) => el("th", { textContent: h }))),
              ]),
              el("tbody", {}, data.payment_comparison.rows.map((r) =>
                el("tr", {}, [
                  el("td", { textContent: r.document_id || r.source_label || "Not stated" }),
                  el("td", { className: "mono", textContent: r.version_id || "Not stated" }),
                  el("td", { textContent: r.amount || "Not stated" }),
                  el("td", { textContent: r.payment_date || "Not stated" }),
                  el("td", { textContent: r.status || "Not stated" }),
                  el("td", {}, [
                    r.source_id
                      ? el("button", {
                          type: "button",
                          className: "btn btn--ghost btn--sm",
                          textContent: r.source_id,
                          onClick: () => resolveAndShowSource(r.source_id, r.version_id),
                        })
                      : el("span", { className: "muted-text", textContent: "Not stated" }),
                  ]),
                ])
              )),
            ]),
          ])
        );

        const diffs = data.payment_comparison.version_differences || [];
        if (diffs.length) {
          payWrap.appendChild(el("h4", { className: "serif-h3 mt-16", textContent: "Version differences (v1 vs v2)" }));
          payWrap.appendChild(
            el("div", { className: "table-wrap mt-12" }, [
              el("table", { className: "data-table" }, [
                el("thead", {}, [el("tr", {}, ["Field", "v1 Value", "v2 Value", "Citation"].map((h) => el("th", { textContent: h })))]),
                el("tbody", {}, diffs.map((d) =>
                  el("tr", {}, [
                    el("td", { textContent: d.field || d.label || "Not stated" }),
                    el("td", { textContent: d.v1 || d.previous || "Not stated" }),
                    el("td", { textContent: d.v2 || d.current || "Not stated" }),
                    el("td", {}, [
                      d.source_id
                        ? el("button", {
                            type: "button",
                            className: "btn btn--ghost btn--sm",
                            textContent: d.source_id,
                            onClick: () => resolveAndShowSource(d.source_id, d.version_id),
                          })
                        : el("span", { className: "muted-text", textContent: "Not stated" }),
                    ]),
                  ])
                )),
              ]),
            ])
          );
        }
      }

      clearNode(claimsWrap);
      if (data.status !== "connected" || !data.claims.length) {
        claimsWrap.appendChild(
          buildStateBox(
            "Claim verification checks awaiting artifact (9 expected)",
            data.claim_policy.uncertainty_rule,
            "Pending Artifact",
            "badge--pending",
            "pending"
          )
        );
      } else {
        claimsWrap.appendChild(
          el("div", { className: "table-wrap" }, [
            el("table", { className: "data-table" }, [
              el("thead", {}, [
                el("tr", {}, ["Claim", "Outcome", "Rationale", "Citation"].map((h) => el("th", { textContent: h }))),
              ]),
              el("tbody", {}, data.claims.map((c) =>
                el("tr", {}, [
                  el("td", { textContent: c.claim || c.claim_text || c.claim_id || "Not stated" }),
                  el("td", {}, [el("span", { className: `badge ${outcomeBadgeClass(c.outcome || c.verdict)}`, textContent: c.outcome || c.verdict || "Needs Review" })]),
                  el("td", { textContent: c.rationale || "Not stated" }),
                  el("td", {}, [
                    c.source_id
                      ? el("button", {
                          type: "button",
                          className: "btn btn--ghost btn--sm",
                          textContent: c.source_id,
                          onClick: () => resolveAndShowSource(c.source_id, c.version_id),
                        })
                      : el("span", { className: "muted-text", textContent: "Not stated" }),
                  ]),
                ])
              )),
            ]),
          ])
        );
      }
    } catch (err) {
      if (epoch !== state.matterEpoch || isAbortError(err)) return;
      clearNode(payWrap);
      clearNode(claimsWrap);
      payWrap.appendChild(buildErrorBox("evidence review", err, loadEvidence));
    }
  }

  // ------------------------------------------------------------------
  // Section 5: Meeting Intelligence & Minutes
  // ------------------------------------------------------------------
  function renderMinutesCategory(title, items) {
    return el("div", { className: "panel" }, [
      el("h3", { className: "panel__title", textContent: title }),
      items.length
        ? el("ul", { className: "kv-list" }, items.map((item) =>
            el("li", {}, [
              el("span", { textContent: item.text || item.summary || item.title || "Not stated" }),
              item.source_id
                ? el("button", {
                    type: "button",
                    className: "btn btn--ghost btn--sm",
                    textContent: item.source_id,
                    onClick: () => resolveAndShowSource(item.source_id, item.version_id),
                  })
                : el("span", { className: "muted-text", textContent: item.date || "Not stated" }),
            ])
          ))
        : el("p", { className: "muted-text", textContent: `No ${title.toLowerCase()} recorded.` }),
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
      (data.roles || []).forEach((role) => {
        rolesWrap.appendChild(el("span", { className: "role-tag", textContent: role }));
      });

      clearNode(evalDetail);
      if (data.model_evaluation) {
        evalDetail.appendChild(
          el("pre", { className: "passage-block mono", textContent: JSON.stringify(data.model_evaluation, null, 2) })
        );
      } else {
        evalDetail.textContent = "Classifier evaluation metrics are not connected (awaiting Task 10/11 artifacts).";
      }

      clearNode(wrap);
      if (data.status === "restricted_scope") {
        wrap.appendChild(
          buildStateBox(
            "Private meeting isolated to Client A scope",
            data.message,
            "Matter Restricted",
            "badge--info",
            "restricted"
          )
        );
        return;
      }

      if (data.status !== "connected") {
        wrap.appendChild(
          buildStateBox(
            "Meeting intelligence artifact not connected",
            data.message,
            "Pending Artifact",
            "badge--pending",
            "pending",
            data.expected_artifacts
          )
        );
        return;
      }

      const mins = data.minutes || {};
      wrap.appendChild(
        el("div", { className: "panel" }, [
          el("h3", { className: "panel__title", textContent: "Structured Action Items" }),
          (mins.actions || []).length
            ? el("div", { className: "table-wrap" }, [
                el("table", { className: "data-table" }, [
                  el("thead", {}, [el("tr", {}, ["Action", "Owner", "Deadline", "Status", "Evidence"].map((h) => el("th", { textContent: h })))]),
                  el("tbody", {}, mins.actions.map((a) =>
                    el("tr", {}, [
                      el("td", { textContent: a.text || a.action || "Not stated" }),
                      el("td", { textContent: a.owner || "Not stated" }),
                      el("td", { textContent: a.deadline || "Not stated" }),
                      el("td", { textContent: a.status || "Open" }),
                      el("td", {}, [
                        a.source_id
                          ? el("button", {
                              type: "button",
                              className: "btn btn--ghost btn--sm",
                              textContent: a.source_id,
                              onClick: () => resolveAndShowSource(a.source_id, a.version_id),
                            })
                          : el("span", { className: "muted-text", textContent: "Not stated" }),
                      ]),
                    ])
                  )),
                ]),
              ])
            : el("p", { className: "muted-text", textContent: "No action items recorded in meeting artifact." }),
        ])
      );

      wrap.appendChild(
        el("div", { className: "minutes-grid" }, [
          renderMinutesCategory("Facts", mins.facts || []),
          renderMinutesCategory("Discussions", mins.discussions || []),
          renderMinutesCategory("Decisions", mins.decisions || []),
          renderMinutesCategory("Required Documents", mins.required_documents || []),
          renderMinutesCategory("Risks", mins.risks || []),
          renderMinutesCategory("Dates & Deadlines", mins.dates || []),
        ])
      );

      const spans = data.transcript_spans || [];
      if (spans.length) {
        wrap.appendChild(
          el("div", { className: "panel mt-16" }, [
            el("h3", { className: "panel__title", textContent: `Transcript Spans (${spans.length})` }),
            el("div", { className: "span-list" }, spans.map((sp) =>
              el("div", { className: "span-item" }, [
                el("div", { className: "span-item__head" }, [
                  el("span", { className: "role-tag", textContent: sp.role || "OTHER" }),
                  el("span", { className: "mono muted-text", textContent: sp.timestamp || sp.span_id || "No timestamp" }),
                ]),
                el("div", { textContent: sp.text || "No transcript text." }),
              ])
            )),
          ])
        );
      }
    } catch (err) {
      if (epoch !== state.matterEpoch || isAbortError(err)) return;
      clearNode(wrap);
      wrap.appendChild(buildErrorBox("meeting intelligence", err, loadMeetings));
    }
  }

  // ------------------------------------------------------------------
  // Section 6: Evaluation & Dependability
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
        wrap.appendChild(
          buildStateBox(
            "Task 11 regression & evaluation report not connected",
            data.reason,
            "Pending Artifact",
            "badge--pending",
            "pending",
            data.expected_artifacts
          )
        );

        wrap.appendChild(
          el("div", { className: "eval-grid mt-16" }, [
            el("div", { className: "panel" }, [
              el("h3", { className: "panel__title", textContent: "Runtime isolation guarantees" }),
              el("ul", { className: "kv-list" }, [
                ["Backend matter guard", "Active"],
                ["public_eval exclusion rule", "Enforced"],
                ["Client A cached entries", String(data.isolation_checks.cache_counts_by_matter.client_a || 0)],
                ["Client B cached entries", String(data.isolation_checks.cache_counts_by_matter.client_b || 0)],
                ["Public cached entries", String(data.isolation_checks.cache_counts_by_matter.public || 0)],
              ].map(([k, v]) => el("li", {}, [el("strong", { textContent: k }), el("span", { className: "mono", textContent: v })]))),
            ]),
            el("div", { className: "panel" }, [
              el("h3", { className: "panel__title", textContent: "Documented limitations" }),
              el("ul", { className: "kv-list" }, (data.known_limitations || []).map((l) =>
                el("li", {}, [el("span", { className: "muted-text", textContent: l })])
              )),
            ]),
          ])
        );
        return;
      }

      const rep = data.report || {};
      const sections = [
        ["Retrieval Metrics (Recall@5 / MRR@5)", rep.retrieval_metrics],
        ["Reranker A/B Comparison", rep.reranker_ab],
        ["Meeting Classifier Metrics", rep.meeting_classifier_metrics],
        ["Claim Verification Metrics", rep.claim_verification_metrics],
        ["Scoped Cache Benchmark", rep.cache_benchmark],
      ].filter(([, val]) => val !== undefined && val !== null);

      if (sections.length) {
        wrap.appendChild(
          el("div", { className: "eval-grid" }, sections.map(([label, val]) =>
            el("div", { className: "panel" }, [
              el("h3", { className: "panel__title", textContent: label }),
              typeof val === "object"
                ? el("ul", { className: "kv-list" }, Object.entries(val).map(([k, v]) =>
                    el("li", {}, [
                      el("strong", { textContent: k }),
                      el("span", { className: "mono", textContent: typeof v === "object" ? JSON.stringify(v) : String(v) }),
                    ])
                  ))
                : el("p", { textContent: String(val) }),
            ])
          ))
        );
      }

      wrap.appendChild(
        el("details", { className: "disclosure" }, [
          el("summary", { textContent: "Raw connected Task 11 evaluation report JSON" }),
          el("div", { className: "disclosure__body" }, [
            el("pre", { className: "passage-block mono", textContent: JSON.stringify(rep, null, 2) }),
          ]),
        ])
      );
    } catch (err) {
      if (epoch !== state.matterEpoch || isAbortError(err)) return;
      clearNode(wrap);
      wrap.appendChild(buildErrorBox("evaluation report", err, loadEvaluation));
    }
  }

  // ------------------------------------------------------------------
  // Section 7: Sources & Audit Trail
  // ------------------------------------------------------------------
  async function loadSources() {
    const epoch = state.matterEpoch;
    const signal = state.matterController ? state.matterController.signal : undefined;
    const wrap = document.getElementById("sources-container");
    const auditBody = document.getElementById("audit-tbody");
    try {
      const data = await apiGet("/api/sources", {
        matter: state.matter,
        q: document.getElementById("src-search").value.trim(),
        offset: state.sourcesOffset,
        limit: state.sourcesLimit,
      }, signal);
      if (epoch !== state.matterEpoch) return;

      clearNode(wrap);
      if (data.status !== "connected") {
        wrap.appendChild(
          buildStateBox(
            "Task 9 unified evidence registry not connected",
            data.reason,
            "Pending Artifact",
            "badge--pending",
            "pending",
            data.expected_artifacts
          )
        );
      } else if (!data.sources.length) {
        wrap.appendChild(buildStateBox("No authorized sources matched", "Try another search query.", "0 matches", "badge--info", ""));
      } else {
        wrap.appendChild(
          el("div", { className: "table-wrap" }, [
            el("table", { className: "data-table" }, [
              el("thead", {}, [el("tr", {}, ["Source ID", "Matter", "Document", "Version", "Locator", "Inspect"].map((h) => el("th", { textContent: h })))]),
              el("tbody", {}, data.sources.map((s) =>
                el("tr", {}, [
                  el("td", { className: "mono", textContent: s.source_id || s.id || "N/A" }),
                  el("td", { className: "mono", textContent: s.matter_id || s.matter || "public" }),
                  el("td", { className: "mono", textContent: s.document_id || "N/A" }),
                  el("td", { className: "mono", textContent: s.version_id || s.version || "N/A" }),
                  el("td", { textContent: s.locator || s.page || s.span || "N/A" }),
                  el("td", {}, [
                    el("button", {
                      type: "button",
                      className: "btn btn--secondary btn--sm",
                      textContent: "Open",
                      onClick: () => resolveAndShowSource(s.source_id || s.id, s.version_id || s.version),
                    }),
                  ]),
                ])
              )),
            ]),
          ])
        );
        wrap.appendChild(
          el("div", { className: "pagination-row" }, [
            el("span", { textContent: `Showing ${data.offset + 1}–${Math.min(data.offset + data.sources.length, data.total)} of ${data.total}` }),
            el("div", { className: "flex-gap-8" }, [
              el("button", {
                type: "button",
                className: "btn btn--secondary btn--sm",
                disabled: data.offset <= 0,
                textContent: "Previous",
                onClick: () => { state.sourcesOffset = Math.max(0, state.sourcesOffset - state.sourcesLimit); loadSources(); },
              }),
              el("button", {
                type: "button",
                className: "btn btn--secondary btn--sm",
                disabled: data.offset + data.sources.length >= data.total,
                textContent: "Next",
                onClick: () => { state.sourcesOffset += state.sourcesLimit; loadSources(); },
              }),
            ]),
          ])
        );
      }

      clearNode(auditBody);
      const rows = data.audit_log || [];
      if (!rows.length) {
        auditBody.appendChild(
          el("tr", {}, [el("td", { colSpan: "5", className: "muted-text", textContent: "No scoped audit events recorded yet." })])
        );
      } else {
        rows.forEach((entry) => {
          auditBody.appendChild(
            el("tr", {}, [
              el("td", { className: "mono", textContent: entry.timestamp }),
              el("td", { className: "mono", textContent: entry.matter_id }),
              el("td", { textContent: entry.action }),
              el("td", { className: "mono", textContent: entry.target }),
              el("td", { textContent: entry.detail }),
            ])
          );
        });
      }
    } catch (err) {
      if (epoch !== state.matterEpoch || isAbortError(err)) return;
      clearNode(wrap);
      wrap.appendChild(buildErrorBox("evidence registry", err, loadSources));
    }
  }

  async function exportAuditJson() {
    showSourceFeedback("Preparing scoped audit export…");
    try {
      const res = await fetch(`/api/export/audit?matter=${encodeURIComponent(state.matter)}`);
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.error || `Export failed (${res.status})`);
      }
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
    await Promise.allSettled([
      loadOverview(),
      loadDocuments(),
      loadEvidence(),
      loadMeetings(),
      loadEvaluation(),
      loadSources(),
    ]);
  }

  // ------------------------------------------------------------------
  // Scrollspy for sticky anchor navigation
  // ------------------------------------------------------------------
  function initScrollSpy() {
    const links = Array.from(document.querySelectorAll(".anchor-link"));
    const sections = links.map((a) => document.getElementById(a.dataset.section)).filter(Boolean);
    if (!("IntersectionObserver" in window) || !sections.length) return;

    const observer = new IntersectionObserver(
      (entries) => {
        if (state.page !== "workspace") return;
        const visible = entries.filter((en) => en.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (!visible.length) return;
        setActiveAnchor(visible[0].target.id);
      },
      { rootMargin: "-130px 0px -55% 0px", threshold: 0.01 }
    );
    sections.forEach((sec) => observer.observe(sec));
  }

  // ------------------------------------------------------------------
  // Event bindings
  // ------------------------------------------------------------------
  function bindEvents() {
    document.querySelectorAll('[data-action="enter-workspace"]').forEach((btn) => {
      btn.addEventListener("click", () => showPage("workspace", "overview"));
    });
    document.querySelectorAll('[data-action="back-welcome"]').forEach((btn) => {
      btn.addEventListener("click", () => showPage("welcome"));
    });

    document.querySelectorAll(".anchor-link").forEach((link) => {
      link.addEventListener("click", (e) => {
        const secId = link.dataset.section;
        if (!secId) return;
        e.preventDefault();
        setActiveAnchor(secId);
        if (window.location.hash !== `#${secId}`) {
          window.history.pushState({ page: "workspace", section: secId }, "", `#${secId}`);
        }
        const target = document.getElementById(secId);
        if (target) target.scrollIntoView({ behavior: "smooth" });
      });
    });

    window.addEventListener("hashchange", () => {
      const route = parseRouteFromLocation();
      const skipReload = route.page === "workspace" && state.page === "workspace";
      showPage(route.page, route.section, { updateHash: false, skipReload });
    });

    window.addEventListener("popstate", () => {
      const route = parseRouteFromLocation();
      const skipReload = route.page === "workspace" && state.page === "workspace";
      showPage(route.page, route.section, { updateHash: false, skipReload });
    });

    document.getElementById("matter-selector").addEventListener("change", (e) => {
      state.matter = e.target.value;
      clearMatterSpecificUI();
      announce(`Switched active matter to ${e.target.options[e.target.selectedIndex].text}. Cleared previous client-specific state.`);
      loadWorkspaceData();
    });

    document.getElementById("doc-filter-apply").addEventListener("click", loadDocuments);
    document.getElementById("doc-filter-reset").addEventListener("click", () => {
      document.getElementById("doc-filter-q").value = "";
      document.getElementById("doc-filter-type").value = "";
      document.getElementById("doc-filter-lang").value = "";
      document.getElementById("doc-filter-version").value = "";
      loadDocuments();
    });
    document.getElementById("doc-filter-q").addEventListener("keydown", (e) => {
      if (e.key === "Enter") { e.preventDefault(); loadDocuments(); }
    });
    ["doc-filter-type", "doc-filter-lang", "doc-filter-version"].forEach((id) => {
      document.getElementById(id).addEventListener("change", loadDocuments);
    });

    document.getElementById("research-form").addEventListener("submit", executeResearch);
    document.querySelectorAll(".chip-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.getElementById("research-query").value = btn.dataset.query || "";
        executeResearch();
      });
    });

    document.getElementById("ev-version-select").addEventListener("change", loadEvidence);

    document.getElementById("src-search-btn").addEventListener("click", () => {
      state.sourcesOffset = 0;
      loadSources();
    });
    document.getElementById("src-search").addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        state.sourcesOffset = 0;
        loadSources();
      }
    });
    document.getElementById("src-resolve-btn").addEventListener("click", () => {
      resolveAndShowSource(document.getElementById("src-resolve-id").value);
    });
    document.getElementById("src-resolve-id").addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        resolveAndShowSource(document.getElementById("src-resolve-id").value);
      }
    });
    document.getElementById("src-export-btn").addEventListener("click", exportAuditJson);

    document.getElementById("drawer-close").addEventListener("click", closeDrawer);
    document.getElementById("drawer-backdrop").addEventListener("click", closeDrawer);
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !document.getElementById("detail-drawer").hidden) {
        closeDrawer();
      } else {
        trapDrawerFocus(e);
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    bindEvents();
    initScrollSpy();
    loadSystemStatus();
    const initial = parseRouteFromLocation();
    if (initial.page === "workspace") {
      showPage("workspace", initial.section, { updateHash: false, instant: true });
    }
  });
})();
