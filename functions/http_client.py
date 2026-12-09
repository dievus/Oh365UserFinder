"""Shared HTTP helpers: one Session, timeouts, and status handling."""

from __future__ import annotations

from typing import Any, Mapping, Optional, Union

import requests

# Network timeout for every HTTP call (distinct from --timeout inter-request delay).
REQUEST_TIMEOUT = 30

MS_CREDENTIAL_URL = "https://login.microsoftonline.com/common/GetCredentialType"
# Existing ROPC endpoint/client this tool already uses. Classifier correctness
# does not depend on swapping the resource; keep the request shape stable.
TOKEN_URL = "https://login.microsoft.com/common/oauth2/token"
PUBLIC_CLIENT_ID = "4345a7b9-9a63-4910-a426-35363201d503"
TOKEN_RESOURCE = "https://graph.windows.net"


class RequestError(Exception):
    """Raised when a request fails in a recoverable way."""


def create_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json",
        }
    )
    return session


def request_json(
    session: requests.Session,
    method: str,
    url: str,
    *,
    json_body: Optional[Mapping[str, Any]] = None,
    data: Optional[Union[Mapping[str, str], str]] = None,
    params: Optional[Mapping[str, str]] = None,
    timeout: float = REQUEST_TIMEOUT,
) -> requests.Response:
    """Perform an HTTP request with timeout and basic status handling."""
    headers = {}
    if isinstance(data, str):
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    try:
        response = session.request(
            method,
            url,
            json=json_body,
            data=data,
            params=params,
            headers=headers or None,
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise RequestError(f"request failed: {exc}") from exc

    if response.status_code >= 500:
        raise RequestError(f"server error HTTP {response.status_code} for {url}")

    # Token endpoint returns 400 with AADSTS bodies for expected auth failures.
    if response.status_code >= 400 and "login.microsoft" not in url:
        raise RequestError(f"HTTP {response.status_code} for {url}")

    return response
