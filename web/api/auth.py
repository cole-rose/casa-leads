"""Bearer token auth for all /api/* routes.

Accepts the token via:
  - Authorization: Bearer <token>  header (all endpoints)
  - ?token=<token>                 query param (SSE endpoint, EventSource can't set headers)
"""
from typing import Optional

from fastapi import HTTPException, Query, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

import config  # noqa: E402  (sys.path set by web/api/__init__.py)

_security = HTTPBearer(auto_error=False)


def verify_token(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(_security),
    token: Optional[str] = Query(None),
) -> str:
    tok = credentials.credentials if credentials else token
    if not config.DASHBOARD_TOKEN:
        raise HTTPException(status_code=500, detail="DASHBOARD_TOKEN not configured")
    if tok != config.DASHBOARD_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid or missing token")
    return tok
