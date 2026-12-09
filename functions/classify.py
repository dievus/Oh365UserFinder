"""Response parsers for GetCredentialType enumeration and token spray results."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Optional


# GetCredentialType IfExistsResult values used by the ESTS client.
IF_EXISTS_VALID = frozenset({0, 5, 6})
IF_EXISTS_INVALID = frozenset({1})
IF_EXISTS_THROTTLED = frozenset({2})

IF_EXISTS_LABELS = {
    -1: "Unknown",
    0: "Exists",
    1: "NotExist",
    2: "Throttled",
    4: "Error",
    5: "ExistsInOtherMicrosoftIDP",
    6: "ExistsInBothIDPs",
}


@dataclass(frozen=True)
class EnumOutcome:
    kind: str
    message: str
    counts_as_valid: bool = False
    if_exists: Optional[int] = None
    throttle_status: Optional[int] = None
    desktop_sso: bool = False


@dataclass(frozen=True)
class SprayOutcome:
    kind: str
    message: str
    counts_as_credential: bool = False
    code: Optional[str] = None


# AADSTS codes observed on the ROPC /token response this tool already uses.
# Only outcomes that indicate the supplied password was accepted increment
# the credential counter. CA, SSO, expired, and client-config errors do not.
SPRAY_CODE_MAP = {
    "50034": SprayOutcome(
        "account_not_found",
        "Invalid Account! [-]",
        False,
        "50034",
    ),
    "50126": SprayOutcome(
        "invalid_credentials",
        "Invalid Credentials! [-]",
        False,
        "50126",
    ),
    "50053": SprayOutcome(
        "locked_out",
        "LOCKOUT DETECTED! [!]",
        False,
        "50053",
    ),
    "50055": SprayOutcome(
        "password_expired",
        "Expired Password [!]",
        False,
        "50055",
    ),
    "50057": SprayOutcome(
        "account_disabled",
        "Account disabled. [!]",
        False,
        "50057",
    ),
    "50076": SprayOutcome(
        "mfa_required",
        "VALID PASSWORD - MFA ENABLED [+]",
        True,
        "50076",
    ),
    "50079": SprayOutcome(
        "mfa_enrollment",
        "VALID PASSWORD - MFA NOT YET CONFIGURED [+]",
        True,
        "50079",
    ),
    "50005": SprayOutcome(
        "device_policy",
        "SSO / device Conditional Access [!]",
        False,
        "50005",
    ),
    "50158": SprayOutcome(
        "conditional_access",
        "Conditional access / external challenge [!]",
        False,
        "50158",
    ),
    "53003": SprayOutcome(
        "conditional_access",
        "Blocked by Conditional Access [!]",
        False,
        "53003",
    ),
    "7000218": SprayOutcome(
        "client_misconfigured",
        "Token request missing client secret/assertion [!]",
        False,
        "7000218",
    ),
}


_AADSTS_RE = re.compile(r"AADSTS(\d+)", re.IGNORECASE)


def parse_json_body(body: str) -> Any:
    """Parse a response body as JSON, raising ValueError on failure."""
    try:
        return json.loads(body)
    except json.JSONDecodeError as exc:
        raise ValueError(f"non-JSON response: {exc}") from exc


def _find_key(data: Any, key: str) -> Any:
    if isinstance(data, dict):
        if key in data:
            return data[key]
        for value in data.values():
            found = _find_key(value, key)
            if found is not None:
                return found
    elif isinstance(data, list):
        for item in data:
            found = _find_key(item, key)
            if found is not None:
                return found
    return None


def extract_aadsts_codes(payload: Any, raw_text: str = "") -> list[str]:
    """Return AADSTS numeric codes from error_codes and/or error_description."""
    codes: list[str] = []
    if isinstance(payload, dict):
        for item in payload.get("error_codes") or []:
            codes.append(str(item))
        description = payload.get("error_description") or payload.get("error") or ""
        if isinstance(description, str):
            codes.extend(_AADSTS_RE.findall(description))
    if raw_text:
        codes.extend(_AADSTS_RE.findall(raw_text))
    # Preserve order, drop duplicates.
    seen = set()
    ordered = []
    for code in codes:
        if code not in seen:
            seen.add(code)
            ordered.append(code)
    return ordered


def classify_enum_response(body: str) -> EnumOutcome:
    """Map a GetCredentialType JSON body to an enumeration outcome."""
    payload = parse_json_body(body)
    if not isinstance(payload, dict):
        raise ValueError("enumeration response was not a JSON object")

    if_exists = payload.get("IfExistsResult")
    throttle_status = payload.get("ThrottleStatus", 0)
    desktop_sso = _find_key(payload, "DesktopSsoEnabled") is True

    if throttle_status in (1, 2) or if_exists in IF_EXISTS_THROTTLED:
        return EnumOutcome(
            "throttled",
            "Throttled - retrying after backoff",
            False,
            if_exists if isinstance(if_exists, int) else None,
            throttle_status if isinstance(throttle_status, int) else None,
            desktop_sso,
        )

    # IfExistsResult is the per-user signal. DesktopSsoEnabled is only a
    # tenant-wide capability flag (Seamless SSO) and is returned for both
    # existing and missing users, so it must never override IfExistsResult.
    # Keep normal output clean; -v prints the full EnumOutcome including
    # if_exists/desktop_sso.
    if if_exists in IF_EXISTS_INVALID:
        return EnumOutcome(
            "invalid",
            "Invalid Email Found! [-]",
            False,
            if_exists,
            throttle_status if isinstance(throttle_status, int) else None,
            desktop_sso,
        )

    if if_exists in IF_EXISTS_VALID:
        label = IF_EXISTS_LABELS.get(if_exists, str(if_exists))
        return EnumOutcome(
            "valid",
            f"Valid Email Found! [+] ({label})",
            True,
            if_exists,
            throttle_status if isinstance(throttle_status, int) else None,
            desktop_sso,
        )

    if desktop_sso:
        # Desktop SSO is on, but Microsoft gave no usable per-user answer.
        return EnumOutcome(
            "desktop_sso",
            f"Desktop SSO enabled, but IfExistsResult={if_exists!r} is inconclusive [!]",
            False,
            if_exists if isinstance(if_exists, int) else None,
            throttle_status if isinstance(throttle_status, int) else None,
            desktop_sso,
        )

    return EnumOutcome(
        "unknown",
        f"Unexpected IfExistsResult={if_exists!r}",
        False,
        if_exists if isinstance(if_exists, int) else None,
        throttle_status if isinstance(throttle_status, int) else None,
        desktop_sso,
    )


def classify_spray_response(body: str) -> SprayOutcome:
    """Map a token endpoint JSON body to a spray outcome."""
    try:
        payload = parse_json_body(body)
    except ValueError:
        return SprayOutcome(
            "parse_error",
            "Non-JSON token response [!]",
            False,
        )

    if isinstance(payload, dict) and payload.get("access_token"):
        return SprayOutcome(
            "valid_password",
            "VALID PASSWORD! [+]",
            True,
        )

    codes = extract_aadsts_codes(payload if isinstance(payload, dict) else {}, body)
    description = ""
    if isinstance(payload, dict):
        description = str(payload.get("error_description") or "")

    if "user account is disabled" in description.lower() or "50057" in codes:
        return SPRAY_CODE_MAP["50057"]

    for code in codes:
        if code in SPRAY_CODE_MAP:
            return SPRAY_CODE_MAP[code]

    if codes:
        joined = ", ".join(codes)
        return SprayOutcome(
            "unknown_code",
            f"Unrecognized AADSTS code(s): {joined} [!]",
            False,
            codes[0],
        )

    err = ""
    if isinstance(payload, dict):
        err = str(payload.get("error") or payload.get("error_description") or "")
    detail = err[:120] if err else "empty/unknown response"
    return SprayOutcome(
        "unknown",
        f"Unrecognized response: {detail} [!]",
        False,
    )
