from types import SimpleNamespace

import functions.enum as enum_mod


class _FakeResponse:
    status_code = 200
    text = '{"IfExistsResult": 5, "ThrottleStatus": 0}'


def test_enumeration_requests_other_idp_support(monkeypatch):
    """A bare Username body produces false negatives for passwordless users."""
    captured = {}

    def fake_request_json(session, method, url, **kwargs):
        captured["json_body"] = kwargs.get("json_body")
        return _FakeResponse()

    monkeypatch.setattr(enum_mod, "request_json", fake_request_json)
    args = SimpleNamespace(verbose=False, timeout=None)

    outcome = enum_mod._check_email(object(), "user@example.com", args)

    assert captured["json_body"]["Username"] == "user@example.com"
    assert captured["json_body"]["IsOtherIdpSupported"] is True
    # IfExistsResult=5 (ExistsInOtherMicrosoftIDP) must count as valid.
    assert outcome.kind == "valid"
    assert outcome.counts_as_valid is True
