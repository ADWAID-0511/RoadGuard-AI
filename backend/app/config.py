"""Environment-aware application configuration."""
from __future__ import annotations

import os
from typing import Optional

DEVELOPMENT_JWT_SECRET = "roadguard-development-only-secret-do-not-use-in-production"
MIN_PRODUCTION_JWT_SECRET_LENGTH = 32


def load_jwt_secret(
    environment: Optional[str] = None,
    configured_secret: Optional[str] = None,
) -> str:
    """Load the JWT secret, requiring an explicit strong value in production."""
    mode = (environment if environment is not None else os.getenv("ROADGUARD_ENV", "development"))
    mode = mode.strip().lower()
    secret = configured_secret if configured_secret is not None else os.getenv("ROADGUARD_SECRET_KEY")

    if mode == "production":
        if (
            secret is None
            or len(secret) < MIN_PRODUCTION_JWT_SECRET_LENGTH
            or not secret.strip()
            or secret != secret.strip()
            or secret == DEVELOPMENT_JWT_SECRET
            or len(set(secret)) < 8
        ):
            raise RuntimeError(
                "Invalid production JWT configuration: set ROADGUARD_SECRET_KEY to a secret of at least 32 characters."
            )
        return secret

    if mode not in {"development", "test"}:
        raise RuntimeError("Invalid ROADGUARD_ENV value; use development, test, or production.")

    if secret is not None:
        return secret
    return DEVELOPMENT_JWT_SECRET


# Validate during import so production fails before serving requests.
JWT_SECRET = load_jwt_secret()
