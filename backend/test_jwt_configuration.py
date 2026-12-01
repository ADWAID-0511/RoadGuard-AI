"""Focused startup tests for environment-specific JWT secret configuration."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _import_config(environment: str, secret: str | None = None) -> subprocess.CompletedProcess[str]:
    child_env = os.environ.copy()
    child_env.pop("ROADGUARD_ENV", None)
    child_env.pop("ROADGUARD_SECRET_KEY", None)
    child_env["ROADGUARD_ENV"] = environment
    if secret is not None:
        child_env["ROADGUARD_SECRET_KEY"] = secret
    return subprocess.run(
        [
            sys.executable,
            "-c",
            "from backend.app.main import app; "
            "from backend.app.auth import SECRET_KEY, create_access_token; "
            "from jose import jwt; "
            "token = create_access_token({'sub': '1'}); "
            "assert jwt.decode(token, SECRET_KEY, algorithms=['HS256'])['sub'] == '1'; "
            "print('configuration loaded and token verified')",
        ],
        cwd=ROOT,
        env=child_env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_development_uses_local_fallback() -> None:
    result = _import_config("development")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "configuration loaded and token verified"


def test_development_accepts_configured_secret() -> None:
    result = _import_config("development", "local-secret")
    assert result.returncode == 0, result.stderr


def test_production_requires_secret_without_disclosing_values() -> None:
    result = _import_config("production")
    assert result.returncode != 0
    assert "Invalid production JWT configuration" in result.stderr
    assert "roadguard-development-only-secret" not in result.stderr


def test_production_rejects_short_secret_without_disclosing_it() -> None:
    secret = "short-secret-value"
    result = _import_config("production", secret)
    assert result.returncode != 0
    assert "Invalid production JWT configuration" in result.stderr
    assert secret not in result.stderr


def test_production_rejects_development_fallback() -> None:
    from backend.app.config import DEVELOPMENT_JWT_SECRET

    result = _import_config("production", DEVELOPMENT_JWT_SECRET)
    assert result.returncode != 0
    assert "Invalid production JWT configuration" in result.stderr
    assert DEVELOPMENT_JWT_SECRET not in result.stderr


def test_production_rejects_low_diversity_placeholder() -> None:
    secret = "a" * 48
    result = _import_config("production", secret)
    assert result.returncode != 0
    assert "Invalid production JWT configuration" in result.stderr
    assert secret not in result.stderr


def test_production_accepts_configured_secret() -> None:
    result = _import_config("production", "copper-harbor_7Violet-Maple!29River$Kite")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "configuration loaded and token verified"
