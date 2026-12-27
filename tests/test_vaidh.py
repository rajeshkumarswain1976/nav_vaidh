"""Automated unit and HTTP integration tests for VAIDH."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

from backend.access_control import (
    MatterAccessError,
    MatterCacheKey,
    ScopedCache,
    is_record_allowed,
)
from backend.config import load_config
from backend.service import VaidhService
from server import build_server


EXPECTED_IMAGES = (
    "01_welcome_courthouse.jpg",
    "02_documents_law_library.jpg",
    "03_legal_research_evidence_desk.jpg",
    "04_courtroom_workspace.jpg",
    "05_claim_verification_justice_scales.jpg",
    "06_legal_reference_open_books.jpg",
    "07_meeting_intelligence_boardroom.jpg",
    "08_workspace_architecture_columns.jpg",
)


class TestMissingArtifactsHonestMode(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.cfg = load_config(artifact_root_override=self.tmpdir.name)
        self.service = VaidhService(self.cfg)

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_status_reports_zero_connected_and_two_pages(self) -> None:
        st = self.service.get_system_status()
        self.assertEqual(st["page_count"], 2)
        self.assertEqual(len(st["workspace_sections"]), 7)
        self.assertEqual(
            [s["title"] for s in st["workspace_sections"]],
            [
                "Workspace Overview",
                "Document Intelligence",
                "Legal Research",
                "Evidence Review & Claim Verification",
                "Meeting Intelligence & Minutes",
                "Evaluation & Dependability",
                "Sources & Audit Trail",
            ],
        )
        self.assertEqual(st["artifact_status"]["connected_count"], 0)
        self.assertEqual(st["artifact_status"]["mode"], "awaiting_backend_handoff")
        self.assertFalse(st["hindi_contract_act_page_2_accepted"])

    def test_no_fabricated_documents_research_claims_or_metrics(self) -> None:
        docs = self.service.get_documents("client_a")
        self.assertEqual(docs["status"], "unavailable")
        self.assertEqual(docs["documents"], [])
        self.assertEqual(docs["hindi_contract_act_page_2_status"], "Review required")

        res = self.service.run_research("client_a", "Q10")
        self.assertTrue(res["abstained"])
        self.assertEqual(res["supporting_evidence"], [])

        ev = self.service.get_evidence_review("client_a")
        self.assertEqual(ev["status"], "unavailable")
        self.assertEqual(ev["payment_comparison"]["petition_payment_date"], "Not stated")
        self.assertEqual(ev["claims"], [])

        mtg_b = self.service.get_meetings("client_b")
        self.assertEqual(mtg_b["status"], "restricted_scope")

        ev_rep = self.service.get_evaluation("public")
        self.assertEqual(ev_rep["status"], "unavailable")
        self.assertIsNone(ev_rep["retrieval_metrics"])


class TestMatterIsolationWithTempFixtures(unittest.TestCase):
    """Uses isolated temporary test files only (never shipped as app data)."""

    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        root = Path(self.tmpdir.name)

        (root / "documents.json").write_text(
            json.dumps(
                [
                    {
                        "document_id": "doc_a_resp",
                        "filename": "client_a_response_v2.pdf",
                        "matter_id": "client_a",
                        "doc_type": "response",
                        "language": "en",
                        "version_id": "v2",
                        "processing_status": "Indexed",
                    },
                    {
                        "document_id": "doc_a_resp",
                        "filename": "client_a_response_v1.pdf",
                        "matter_id": "client_a",
                        "doc_type": "response",
                        "language": "en",
                        "version_id": "v1",
                        "processing_status": "Historical",
                    },
                    {
                        "document_id": "doc_b_brief",
                        "filename": "client_b_brief.pdf",
                        "matter_id": "client_b",
                        "doc_type": "brief",
                        "language": "en",
                        "version_id": "v1",
                        "processing_status": "Indexed",
                    },
                    {
                        "document_id": "doc_hindi_contract",
                        "filename": "hindi_contract_act.pdf",
                        "matter_id": "public",
                        "doc_type": "statute",
                        "language": "hi",
                        "version_id": "v1",
                        "processing_status": "Indexed",
                    },
                ]
            ),
            encoding="utf-8",
        )

        (root / "evidence_registry.jsonl").write_text(
            "\n".join(
                [
                    json.dumps(
                        {
                            "source_id": "SRC_A_V1",
                            "matter_id": "client_a",
                            "document_id": "doc_a_resp",
                            "version_id": "v1",
                            "locator": "p.1",
                            "text": "Client A confidential v1 text",
                        }
                    ),
                    json.dumps(
                        {
                            "source_id": "SRC_B_1",
                            "matter_id": "client_b",
                            "document_id": "doc_b_brief",
                            "version_id": "v1",
                            "locator": "p.2",
                            "text": "Client B confidential text",
                        }
                    ),
                    json.dumps(
                        {
                            "source_id": "SRC_PUB_1",
                            "matter_id": "public",
                            "document_id": "doc_hindi_contract",
                            "version_id": "v1",
                            "locator": "p.1",
                            "text": "Public statute passage",
                        }
                    ),
                    json.dumps(
                        {
                            "source_id": "SRC_EVAL_MEETING",
                            "matter_id": "public_eval",
                            "document_id": "eval_mtg",
                            "version_id": "v1",
                            "locator": "span 1",
                            "text": "Must never surface as public client evidence",
                        }
                    ),
                ]
            ),
            encoding="utf-8",
        )

        (root / "claims.json").write_text(
            json.dumps(
                {
                    "payment_comparison": [
                        {"matter_id": "client_a", "version_id": "v2", "document_id": "petition", "payment_date": None, "amount": "TEST_AMT_V2"},
                        {"matter_id": "client_a", "version_id": "v1", "document_id": "response", "payment_date": "2024-01-01", "amount": "TEST_AMT_V1"},
                    ],
                    "claims": [
                        {"matter_id": "client_a", "claim_id": "C1", "outcome": "Needs Review", "source_id": "SRC_A_V1"},
                        {"matter_id": "client_b", "claim_id": "C2", "outcome": "Supported", "source_id": "SRC_B_1"},
                    ],
                }
            ),
            encoding="utf-8",
        )

        (root / "meeting_outputs.json").write_text(
            json.dumps(
                {
                    "transcript_spans": [
                        {"matter_id": "client_a", "span_id": "S1", "role": "ACTION_ITEM", "text": "Prepare filing"},
                        {"matter_id": "public_eval", "span_id": "S_EVAL", "role": "FACT", "text": "Eval leakage check"},
                    ],
                    "minutes": {
                        "actions": [
                            {"matter_id": "client_a", "text": "Send notice", "owner": "", "deadline": None, "source_id": "SRC_A_V1"}
                        ],
                        "facts": [
                            {"matter_id": "client_a", "text": "Client A private fact", "source_id": "SRC_A_V1"},
                            {"matter_id": "public", "text": "Public record must not mix into private minutes"},
                            {"matter_id": "public_eval", "text": "Eval row must not leak"},
                        ],
                    },
                }
            ),
            encoding="utf-8",
        )

        (root / "research_outputs.json").write_text(
            json.dumps(
                [
                    {
                        "query_id": "Q10",
                        "query": "Q10 payment notice terms",
                        "matter_id": "client_a",
                        "supporting_evidence": [
                            {"source_id": "SRC_A_V1", "matter_id": "client_a", "court": "Delhi High Court", "date": "2024-05-01", "doc_type": "response", "passage": "Notice excerpt"},
                            {"source_id": "SRC_B_1", "matter_id": "client_b", "court": "Supreme Court", "date": "2024-06-01", "doc_type": "brief", "passage": "Must be filtered out"},
                        ],
                    }
                ]
            ),
            encoding="utf-8",
        )

        self.cfg = load_config(artifact_root_override=str(root))
        self.service = VaidhService(self.cfg)

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_a_to_b_and_b_to_a_isolation(self) -> None:
        a_docs = {d["document_id"] for d in self.service.get_documents("client_a")["documents"]}
        b_docs = {d["document_id"] for d in self.service.get_documents("client_b")["documents"]}
        p_docs = {d["document_id"] for d in self.service.get_documents("public")["documents"]}

        self.assertIn("doc_a_resp", a_docs)
        self.assertNotIn("doc_b_brief", a_docs)
        self.assertIn("doc_b_brief", b_docs)
        self.assertNotIn("doc_a_resp", b_docs)
        self.assertEqual(p_docs, {"doc_hindi_contract"})

        with self.assertRaises(MatterAccessError):
            self.service.resolve_source("client_b", "SRC_A_V1")
        with self.assertRaises(MatterAccessError):
            self.service.resolve_source("client_a", "SRC_B_1")
        with self.assertRaises(MatterAccessError):
            self.service.resolve_source("public", "SRC_EVAL_MEETING")

    def test_v1_historical_notice_and_missing_date_and_hindi_flag(self) -> None:
        resolved = self.service.resolve_source("client_a", "SRC_A_V1", "v1")
        self.assertIn("newer_version_notice", resolved["source"])

        ev_v2 = self.service.get_evidence_review("client_a", "v2")
        self.assertEqual(ev_v2["payment_comparison"]["rows"][0]["payment_date"], "Not stated")
        self.assertEqual([c["claim_id"] for c in ev_v2["claims"]], ["C1"])

        ev_v1 = self.service.get_evidence_review("client_a", "v1")
        self.assertIsNotNone(ev_v1["newer_version_notice"])

        docs_pub = self.service.get_documents("public")["documents"]
        self.assertEqual(docs_pub[0]["page_2_review_status"], "Review required")

    def test_meeting_isolation_and_absent_owner_deadline(self) -> None:
        mtg_a = self.service.get_meetings("client_a")
        self.assertEqual(len(mtg_a["transcript_spans"]), 1)
        self.assertEqual(mtg_a["minutes"]["actions"][0]["owner"], "Not stated")
        self.assertEqual(mtg_a["minutes"]["actions"][0]["deadline"], "Not stated")

        mtg_b = self.service.get_meetings("client_b")
        self.assertEqual(mtg_b["status"], "restricted_scope")
        self.assertEqual(mtg_b["transcript_spans"], [])

    def test_cache_key_isolation_and_public_eval_guard(self) -> None:
        cache = ScopedCache()
        ka = MatterCacheKey(matter_id="client_a", operation="research", query_digest="abc")
        kb = MatterCacheKey(matter_id="client_b", operation="research", query_digest="abc")
        cache.set(ka, "SECRET_A")
        self.assertIsNone(cache.get(kb))
        self.assertEqual(cache.get(ka), "SECRET_A")
        self.assertFalse(is_record_allowed("public", {"matter_id": "public_eval"}))
        self.assertFalse(is_record_allowed("client_a", {"matter_id": "public_eval"}))

    def test_scoped_export_isolation(self) -> None:
        exp_b = self.service.export_scoped_audit("client_b")
        ids = {s["source_id"] for s in exp_b["sources"]}
        self.assertIn("SRC_B_1", ids)
        self.assertIn("SRC_PUB_1", ids)
        self.assertNotIn("SRC_A_V1", ids)
        self.assertNotIn("SRC_EVAL_MEETING", ids)
        self.assertFalse(exp_b["truncated"])
        self.assertEqual(exp_b["exported_sources_count"], len(exp_b["sources"]))

    def test_audit_fixes_regression(self) -> None:
        # 1. Precomputed research enforces matter isolation + court facet filter + abstention
        q_ok = self.service.run_research("client_a", "Q10", court="Delhi High Court")
        self.assertFalse(q_ok["abstained"])
        self.assertEqual([e["source_id"] for e in q_ok["supporting_evidence"]], ["SRC_A_V1"])
        q_miss = self.service.run_research("client_a", "Q10", court="Bombay High Court")
        self.assertTrue(q_miss["abstained"])
        self.assertEqual(q_miss["supporting_evidence"], [])

        # 2. Private Client A minutes reject both public and public_eval items
        mtg_a = self.service.get_meetings("client_a")
        self.assertEqual([f["text"] for f in mtg_a["minutes"]["facts"]], ["Client A private fact"])

        # 3. Denied cross-matter source resolution is audit-logged
        with self.assertRaises(MatterAccessError):
            self.service.resolve_source("client_b", "SRC_A_V1")
        b_audit = self.service.get_sources("client_b")["audit_log"]
        self.assertTrue(any(e["action"] == "access_denied" and e["target"] == "SRC_A_V1" for e in b_audit))

        # 4. C07-C09 policy note is preserved
        ev = self.service.get_evidence_review("client_a")
        self.assertIn("C07–C09", ev["claim_policy"]["uncertainty_rule"])

        # 5. Client A document detail prefers v2 when version omitted (even if v1 precedes v2)
        root = Path(self.tmpdir.name)
        docs = json.loads((root / "documents.json").read_text(encoding="utf-8"))
        docs.reverse()  # Ensure v1 appears before v2
        (root / "documents.json").write_text(json.dumps(docs), encoding="utf-8")
        self.service.reload_artifacts()
        detail = self.service.get_document_detail("client_a", "doc_a_resp")
        self.assertEqual(detail["document"]["version_id"], "v2")

        # 6. Overview logs current view inside recent_activity
        ov = self.service.get_overview("client_a")
        self.assertEqual(ov["recent_activity"][0]["action"], "view_overview")


class TestHttpServerAndAssets(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.cfg = load_config(port_override=0)
        cls.server = build_server(cls.cfg)
        cls.port = cls.server.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def test_html_contains_two_pages_seven_sections_and_all_eight_images(self) -> None:
        html = urlopen(f"{self.base}/").read().decode("utf-8")
        self.assertIn('data-page="welcome"', html)
        self.assertIn('data-page="workspace"', html)
        order = [
            'id="overview"',
            'id="documents"',
            'id="research"',
            'id="evidence"',
            'id="meetings"',
            'id="evaluation"',
            'id="sources"',
        ]
        positions = [html.index(token) for token in order]
        self.assertEqual(positions, sorted(positions))
        for filename in EXPECTED_IMAGES:
            self.assertIn(f"/assets/vaidh/{filename}", html)

    def test_all_assets_and_static_files_return_200(self) -> None:
        for rel in ["/styles.css", "/app.js", "/assets/vaidh/vaidh_logo.svg"] + [f"/assets/vaidh/{f}" for f in EXPECTED_IMAGES]:
            with urlopen(f"{self.base}{rel}") as resp:
                self.assertEqual(resp.status, 200)
                if rel.endswith(".svg"):
                    self.assertIn("image/svg+xml", resp.headers.get("Content-Type", ""))
                data = resp.read()
                self.assertGreater(len(data), 100)

    def test_path_traversal_blocked(self) -> None:
        with self.assertRaises(HTTPError) as ctx:
            urlopen(f"{self.base}/assets/vaidh/../../server.py")
        self.assertIn(ctx.exception.code, (403, 404))

    def test_api_endpoints_live(self) -> None:
        for ep in [
            "/api/status",
            "/api/overview?matter=client_a",
            "/api/documents?matter=client_b",
            "/api/research?matter=public&q=Q10",
            "/api/evidence?matter=client_a",
            "/api/meetings?matter=client_b",
            "/api/evaluation?matter=public",
            "/api/sources?matter=client_a",
            "/api/export/audit?matter=client_b",
        ]:
            with urlopen(f"{self.base}{ep}") as resp:
                self.assertEqual(resp.status, 200)
                payload = json.loads(resp.read().decode("utf-8"))
                self.assertIsInstance(payload, dict)

    def test_head_favicon_csp_and_bad_pagination(self) -> None:
        from urllib.request import Request

        with urlopen(Request(f"{self.base}/", method="HEAD")) as resp:
            self.assertEqual(resp.status, 200)
            csp = resp.headers.get("Content-Security-Policy", "")
            self.assertIn("style-src 'self'", csp)
            self.assertNotIn("unsafe-inline", csp)

        with urlopen(f"{self.base}/favicon.ico") as resp:
            self.assertEqual(resp.status, 204)

        with self.assertRaises(HTTPError) as ctx:
            urlopen(f"{self.base}/api/sources?matter=client_a&offset=bad&limit=bad")
        self.assertEqual(ctx.exception.code, 400)

        app_js = (Path(__file__).resolve().parent.parent / "web" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("style:", app_js)
        self.assertIn("AbortController", app_js)
        self.assertIn("hashchange", app_js)
        self.assertIn("trapDrawerFocus", app_js)


if __name__ == "__main__":
    unittest.main()
