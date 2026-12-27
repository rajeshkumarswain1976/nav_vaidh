"""Configuration loader for VAIDH.

Supports environment variables and an optional local `.env` file without
requiring external dependencies. Defaults `VAIDH_ARTIFACT_ROOT` to
`backend_data/VAIDH_APP_DATA/` when present. Never hardcodes Kaggle paths.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv_file(env_path: Path) -> Dict[str, str]:
    values: Dict[str, str] = {}
    if not env_path.is_file():
        return values
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key:
                values[key] = val
    except OSError:
        return values
    return values


_DOTENV_CACHE: Dict[str, Any] = {"mtime": -1.0, "values": {}}


def get_live_setting(key: str, default: str = "") -> str:
    """Read setting from OS environment or `.env`, auto-reloading when `.env` changes."""
    if key in os.environ and os.environ[key].strip() != "":
        return os.environ[key].strip()
    env_path = PROJECT_ROOT / ".env"
    try:
        mtime = env_path.stat().st_mtime if env_path.is_file() else -1.0
    except OSError:
        mtime = -1.0
    if mtime != _DOTENV_CACHE["mtime"]:
        _DOTENV_CACHE["mtime"] = mtime
        _DOTENV_CACHE["values"] = _load_dotenv_file(env_path) if mtime >= 0 else {}
    val = _DOTENV_CACHE["values"].get(key, "")
    return val if val != "" else default


@dataclass(frozen=True)
class AppConfig:
    project_root: Path
    assets_dir: Path
    web_dir: Path
    artifact_root: Optional[Path]
    artifact_root_configured: bool
    host: str
    port: int
    default_matter: str
    default_reranker_config: str
    jev_enabled: bool
    jev_api_key: str
    jev_endpoint: str


def load_config(
    artifact_root_override: Optional[str] = None,
    port_override: Optional[int] = None,
) -> AppConfig:
    dotenv = _load_dotenv_file(PROJECT_ROOT / ".env")

    def get_setting(key: str, default: str = "") -> str:
        if key in os.environ and os.environ[key].strip() != "":
            return os.environ[key].strip()
        if key in dotenv and dotenv[key].strip() != "":
            return dotenv[key].strip()
        return default

    raw_root = (
        artifact_root_override.strip()
        if artifact_root_override is not None
        else get_setting("VAIDH_ARTIFACT_ROOT", "")
    )
    if raw_root:
        candidate = Path(raw_root).expanduser()
        if not candidate.is_absolute():
            candidate = (PROJECT_ROOT / candidate).resolve()
        else:
            candidate = candidate.resolve()
        artifact_root: Optional[Path] = candidate
        configured = True
    else:
        preferred = PROJECT_ROOT / "backend_data" / "VAIDH_APP_DATA"
        fallback = PROJECT_ROOT / "artifacts"
        if preferred.is_dir():
            artifact_root = preferred.resolve()
            configured = True
        elif fallback.is_dir():
            artifact_root = fallback.resolve()
            configured = True
        else:
            artifact_root = None
            configured = False

    raw_port = str(port_override) if port_override is not None else get_setting("VAIDH_PORT", "8080")
    try:
        port = int(raw_port)
    except ValueError:
        port = 8080

    host = get_setting("VAIDH_HOST", "127.0.0.1")
    default_matter = get_setting("VAIDH_DEFAULT_MATTER", "client_a")
    if default_matter not in ("client_a", "client_b", "public"):
        default_matter = "client_a"

    reranker_cfg = get_setting("VAIDH_DEFAULT_RERANKER", "A_all_negatives")
    jev_enabled = get_setting("JEV_ENABLED", "auto").lower() in ("1", "true", "yes")
    jev_api_key = get_setting("JEV_API_KEY", "")
    jev_endpoint = get_setting("JEV_ENDPOINT", "")

    return AppConfig(
        project_root=PROJECT_ROOT,
        assets_dir=PROJECT_ROOT / "assets" / "vaidh",
        web_dir=PROJECT_ROOT / "web",
        artifact_root=artifact_root,
        artifact_root_configured=configured,
        host=host,
        port=port,
        default_matter=default_matter,
        default_reranker_config=reranker_cfg,
        jev_enabled=jev_enabled,
        jev_api_key=jev_api_key,
        jev_endpoint=jev_endpoint,
    )
