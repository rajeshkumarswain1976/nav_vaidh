#!/usr/bin/env python3
"""Local HTTP server for the VAIDH two-page legal intelligence application.

Runs using Python 3 standard library only (zero external runtime installs).
Serves both the REST API backed by `backend.service.VaidhService` and the
static frontend assets from `web/` and `assets/vaidh/`.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict
from urllib.parse import parse_qs, unquote, urlparse

from backend.access_control import MatterAccessError
from backend.config import AppConfig, load_config
from backend.service import VaidhService


def make_handler(service: VaidhService, config: AppConfig):
    web_root = config.web_dir.resolve()
    assets_root = config.assets_dir.resolve()

    class VaidhHandler(BaseHTTPRequestHandler):
        server_version = "VAIDH/1.0"

        def log_message(self, format: str, *args: Any) -> None:
            sys.stderr.write(f"[VAIDH] {self.address_string()} - {format % args}\n")

        def _allowed_cors_origin(self) -> str:
            origin = (self.headers.get("Origin") or "").strip().rstrip("/")
            if not origin:
                return ""
            configured = os.environ.get("CORS_ALLOWED_ORIGINS", "").strip()
            if configured:
                allowed = [o.strip().rstrip("/") for o in configured.split(",") if o.strip()]
                if "*" in allowed:
                    return "*"
                return origin if origin in allowed else ""
            # Default: allow Render Static Site origins and local dev
            if origin.endswith(".onrender.com") and origin.startswith("https://"):
                return origin
            if origin.startswith("http://127.0.0.1") or origin.startswith("http://localhost"):
                return origin
            return ""

        def _send_cors_headers(self) -> None:
            allow = self._allowed_cors_origin()
            if allow:
                self.send_header("Access-Control-Allow-Origin", allow)
                self.send_header("Vary", "Origin")
                self.send_header("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Accept, Content-Type")

        def _send_security_headers(self) -> None:
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "same-origin")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; frame-src 'self'; base-uri 'self'; frame-ancestors 'none'",
            )
            self._send_cors_headers()

        def _send_bytes(self, body: bytes, content_type: str, status: HTTPStatus = HTTPStatus.OK, cache_control: str = "no-store", download_name: str = "") -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache_control)
            if download_name:
                self.send_header("Content-Disposition", f'attachment; filename="{download_name}"')
            self._send_security_headers()
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _send_json(self, payload: Dict[str, Any], status: HTTPStatus = HTTPStatus.OK, download_name: str = "") -> None:
            body = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
            self._send_bytes(body, "application/json; charset=utf-8", status, "no-store", download_name)

        def _send_file(self, base_dir: Path, rel_path: str) -> None:
            target = (base_dir / rel_path).resolve()
            try:
                target.relative_to(base_dir)
            except ValueError:
                self._send_json({"error": "Forbidden path."}, HTTPStatus.FORBIDDEN)
                return
            if not target.is_file():
                self._send_json({"error": "Not found."}, HTTPStatus.NOT_FOUND)
                return
            mime, _ = mimetypes.guess_type(str(target))
            if target.suffix.lower() == ".svg":
                mime = "image/svg+xml"
            content = target.read_bytes()
            cc = "public, max-age=86400" if target.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".svg") else "no-cache"
            self._send_bytes(content, f"{mime or 'application/octet-stream'}", HTTPStatus.OK, cc)

        def _q(self, params: Dict[str, list], key: str, default: str = "") -> str:
            vals = params.get(key)
            return vals[0] if vals else default

        def _dispatch_api(self, path: str, params: Dict[str, list]) -> None:
            try:
                if path == "/api/status":
                    self._send_json(service.get_system_status())
                    return

                if path == "/api/overview":
                    self._send_json(service.get_overview(self._q(params, "matter", "")))
                    return

                if path == "/api/documents":
                    self._send_json(
                        service.get_documents(
                            matter_id=self._q(params, "matter", ""),
                            doc_type=self._q(params, "type", ""),
                            language=self._q(params, "language", ""),
                            version=self._q(params, "version", ""),
                            query=self._q(params, "q", ""),
                        )
                    )
                    return

                if path.startswith("/api/pdf/"):
                    doc_id = unquote(path[len("/api/pdf/"):].strip("/"))
                    pdf_path, filename = service.get_pdf_file(
                        matter_id=self._q(params, "matter", ""),
                        document_id=doc_id,
                        version_id=self._q(params, "version", "") or None,
                    )
                    content = pdf_path.read_bytes()
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "application/pdf")
                    self.send_header("Content-Length", str(len(content)))
                    self.send_header("Content-Disposition", f'inline; filename="{filename}"')
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("Content-Security-Policy", "frame-ancestors 'self' https://*.onrender.com http://127.0.0.1:* http://localhost:*")
                    self._send_cors_headers()
                    self.end_headers()
                    if self.command != "HEAD":
                        self.wfile.write(content)
                    return

                if path == "/api/explain":
                    q = self._q(params, "q", "").strip()
                    self._send_json(service.explain_research_with_groq(self._q(params, "matter", ""), q))
                    return

                if path == "/api/decision/evaluate":
                    doc_id = self._q(params, "document_id", "").strip()
                    if not doc_id:
                        self._send_json({"error": "document_id is required."}, HTTPStatus.BAD_REQUEST)
                        return
                    self._send_json(
                        service.evaluate_decision(
                            matter_id=self._q(params, "matter", ""),
                            document_id=doc_id,
                            version_id=self._q(params, "version", "") or None,
                        )
                    )
                    return

                if path.startswith("/api/documents/"):
                    doc_id = unquote(path[len("/api/documents/"):].strip("/"))
                    self._send_json(
                        service.get_document_detail(
                            matter_id=self._q(params, "matter", ""),
                            document_id=doc_id,
                            version_id=self._q(params, "version", "") or None,
                        )
                    )
                    return

                if path == "/api/research":
                    graph_flag = self._q(params, "graph", "false").lower() in ("1", "true", "yes")
                    self._send_json(
                        service.run_research(
                            matter_id=self._q(params, "matter", ""),
                            query=self._q(params, "q", ""),
                            method=self._q(params, "method", "hybrid_rrf_rerank"),
                            reranker=self._q(params, "reranker", ""),
                            court=self._q(params, "court", ""),
                            date_filter=self._q(params, "date", ""),
                            doc_type=self._q(params, "type", ""),
                            include_graph=graph_flag,
                        )
                    )
                    return

                if path == "/api/evidence":
                    self._send_json(
                        service.get_evidence_review(
                            matter_id=self._q(params, "matter", ""),
                            selected_version=self._q(params, "version", "") or None,
                        )
                    )
                    return

                if path == "/api/meetings":
                    self._send_json(service.get_meetings(self._q(params, "matter", "")))
                    return

                if path == "/api/evaluation":
                    self._send_json(service.get_evaluation(self._q(params, "matter", "")))
                    return

                if path == "/api/sources":
                    raw_offset = self._q(params, "offset", "0")
                    raw_limit = self._q(params, "limit", "25")
                    try:
                        offset = int(raw_offset)
                        limit = int(raw_limit)
                    except ValueError:
                        raise ValueError("offset and limit must be integers.")
                    self._send_json(
                        service.get_sources(
                            matter_id=self._q(params, "matter", ""),
                            query=self._q(params, "q", ""),
                            offset=offset,
                            limit=limit,
                        )
                    )
                    return

                if path == "/api/resolve-source":
                    source_id = self._q(params, "source_id", "").strip()
                    if not source_id:
                        self._send_json({"error": "source_id is required."}, HTTPStatus.BAD_REQUEST)
                        return
                    self._send_json(
                        service.resolve_source(
                            matter_id=self._q(params, "matter", ""),
                            source_id=source_id,
                            version_id=self._q(params, "version", "") or None,
                        )
                    )
                    return

                if path == "/api/export/audit":
                    matter = self._q(params, "matter", "")
                    payload = service.export_scoped_audit(matter)
                    self._send_json(
                        payload,
                        HTTPStatus.OK,
                        download_name=f"vaidh_audit_{payload['matter_id']}.json",
                    )
                    return

                self._send_json({"error": f"Unknown API endpoint: {path}"}, HTTPStatus.NOT_FOUND)
            except MatterAccessError as exc:
                self._send_json({"error": str(exc), "code": "MATTER_ACCESS_DENIED"}, HTTPStatus.FORBIDDEN)
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc), "code": "NOT_FOUND"}, HTTPStatus.NOT_FOUND)
            except ValueError as exc:
                self._send_json({"error": str(exc), "code": "INVALID_REQUEST"}, HTTPStatus.BAD_REQUEST)
            except Exception as exc:  # pragma: no cover - defensive runtime boundary
                self._send_json({"error": f"Internal server error: {type(exc).__name__}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

        def do_OPTIONS(self) -> None:
            self.send_response(HTTPStatus.NO_CONTENT)
            self._send_cors_headers()
            self.end_headers()

        def do_HEAD(self) -> None:
            self.do_GET()

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            params = parse_qs(parsed.query, keep_blank_values=False)

            if path == "/favicon.ico":
                self.send_response(HTTPStatus.NO_CONTENT)
                self._send_security_headers()
                self.end_headers()
                return

            if path.startswith("/api/"):
                self._dispatch_api(path, params)
                return

            if path.startswith("/assets/vaidh/"):
                rel = path[len("/assets/vaidh/"):]
                self._send_file(assets_root, rel)
                return

            if path in ("/", "/index.html", "/welcome", "/workspace"):
                self._send_file(web_root, "index.html")
                return

            rel = path.lstrip("/")
            if rel in ("styles.css", "app.js"):
                self._send_file(web_root, rel)
                return

            self._send_json({"error": "Not found."}, HTTPStatus.NOT_FOUND)

    return VaidhHandler


def build_server(config: AppConfig) -> ThreadingHTTPServer:
    service = VaidhService(config)
    handler = make_handler(service, config)
    return ThreadingHTTPServer((config.host, config.port), handler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the VAIDH local web application.")
    parser.add_argument("--artifact-root", default=None, help="Path to VAIDH backend handoff artifacts.")
    parser.add_argument("--port", type=int, default=None, help="HTTP port to listen on (default: 8080).")
    args = parser.parse_args()

    config = load_config(artifact_root_override=args.artifact_root, port_override=args.port)
    server = build_server(config)
    print(f"VAIDH running at http://{config.host}:{config.port}")
    if config.artifact_root:
        print(f"Artifact root: {config.artifact_root}")
    else:
        print("Artifact root: Not configured (running in honest awaiting-artifacts mode)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down VAIDH server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
