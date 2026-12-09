import json
from pathlib import Path

import pytest

from functions.classify import classify_enum_response, classify_spray_response

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("fixture", "kind", "counts"),
    [
        ("spray_access_token.json", "valid_password", True),
        ("spray_7000218.json", "client_misconfigured", False),
        ("spray_53003.json", "conditional_access", False),
        ("spray_50126.json", "invalid_credentials", False),
        ("spray_50076.json", "mfa_required", True),
        ("spray_50055.json", "password_expired", False),
        ("spray_unknown_99999.json", "unknown_code", False),
    ],
)
def test_spray_classifier_fixtures(fixture, kind, counts):
    outcome = classify_spray_response(_load(fixture))
    assert outcome.kind == kind
    assert outcome.counts_as_credential is counts


def test_unknown_spray_code_is_surfaced():
    outcome = classify_spray_response(_load("spray_unknown_99999.json"))
    assert "99999" in outcome.message
    assert outcome.code == "99999"


def test_7000218_is_not_valid_password():
    outcome = classify_spray_response(_load("spray_7000218.json"))
    assert outcome.kind != "valid_password"
    assert "secret" in outcome.message.lower() or "assertion" in outcome.message.lower()


def test_access_token_counts_even_without_error_codes():
    outcome = classify_spray_response(_load("spray_access_token.json"))
    assert outcome.counts_as_credential
    assert "VALID PASSWORD" in outcome.message


@pytest.mark.parametrize(
    ("fixture", "kind", "counts"),
    [
        ("enum_valid_0.json", "valid", True),
        ("enum_valid_5_no_trailing_comma.json", "valid", True),
        ("enum_valid_6.json", "valid", True),
        ("enum_invalid_1.json", "invalid", False),
        ("enum_throttled.json", "throttled", False),
        # DesktopSsoEnabled is tenant-wide: it must not hide a valid user...
        ("enum_desktop_sso_valid.json", "valid", True),
        # ...or turn a missing user into a "desktop SSO" result.
        ("enum_desktop_sso_invalid.json", "invalid", False),
    ],
)
def test_enum_classifier_fixtures(fixture, kind, counts):
    outcome = classify_enum_response(_load(fixture))
    assert outcome.kind == kind
    assert outcome.counts_as_valid is counts


def test_desktop_sso_does_not_override_if_exists_result():
    valid = classify_enum_response(_load("enum_desktop_sso_valid.json"))
    invalid = classify_enum_response(_load("enum_desktop_sso_invalid.json"))

    assert valid.desktop_sso is True
    assert valid.if_exists == 0
    assert valid.message == "Valid Email Found! [+] (Exists)"
    assert valid.counts_as_valid is True

    assert invalid.desktop_sso is True
    assert invalid.if_exists == 1
    assert invalid.message == "Invalid Email Found! [-]"
    assert invalid.counts_as_valid is False


def test_desktop_sso_only_reported_when_if_exists_is_inconclusive():
    body = '{"IfExistsResult": 99, "ThrottleStatus": 0, "EstsProperties": {"DesktopSsoEnabled": true}}'
    outcome = classify_enum_response(body)
    assert outcome.kind == "desktop_sso"
    assert outcome.counts_as_valid is False
    assert "inconclusive" in outcome.message


def test_enum_if_exists_without_trailing_comma_compact():
    # Old regex required a trailing comma and missed terminal values.
    body = '{"Username":"a@b.com","IfExistsResult":5}'
    outcome = classify_enum_response(body)
    assert outcome.kind == "valid"
    assert outcome.if_exists == 5


def test_enum_rejects_non_json():
    with pytest.raises(ValueError):
        classify_enum_response("not-json")


def test_spray_expired_and_ca_do_not_count_as_credentials():
    expired = classify_spray_response(_load("spray_50055.json"))
    ca = classify_spray_response(_load("spray_53003.json"))
    assert not expired.counts_as_credential
    assert not ca.counts_as_credential


def test_fixture_files_are_valid_json():
    for path in FIXTURES.glob("*.json"):
        json.loads(path.read_text(encoding="utf-8"))
