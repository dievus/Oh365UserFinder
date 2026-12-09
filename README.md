# Oh365 User Finder v1.2.0

Oh365UserFinder identifies valid Microsoft 365 accounts and domains by parsing
`GetCredentialType` responses, and can classify ROPC token responses during an
authorized password spray. Throttling is detected and the same name is retried
after a backoff instead of aborting or double-sleeping.

## IfExistsResult

The tool reads `IfExistsResult` from JSON (not substring matches):

| Value | Meaning | Treatment |
|------:|---------|-----------|
| 0 | Exists | Valid |
| 1 | NotExist | Invalid |
| 5 | ExistsInOtherMicrosoftIDP | Valid |
| 6 | ExistsInBothIDPs | Valid |

`ThrottleStatus` of `1`/`2` (or `IfExistsResult` `2`) is treated as throttling.
The same email is retried after the backoff; the inter-request `--timeout` pause
is applied only after a non-throttled result.

### Desktop SSO (`DesktopSsoEnabled`)

`DesktopSsoEnabled` is a **tenant/domain capability flag** for Seamless SSO, not
a per-user login result. Microsoft returns it as `true` for both existing and
missing users in an SSO-enabled tenant, so it never overrides
`IfExistsResult`:

- `IfExistsResult` `0`/`5`/`6` + `DesktopSsoEnabled: true` → **valid**
- `IfExistsResult` `1` + `DesktopSsoEnabled: true` → **invalid**
- Only an unrecognized `IfExistsResult` is reported as `desktop_sso`
  (inconclusive).

### `IsOtherIdpSupported` (required)

The request sent to `GetCredentialType` must include `IsOtherIdpSupported: true`,
matching the real login page. Without it, Microsoft returns `IfExistsResult: 1`
("not found") for accounts whose credential lives in another Microsoft identity
provider, such as passwordless / consumer accounts — even though the account
exists. With it, those accounts correctly return `5`
(`ExistsInOtherMicrosoftIDP`), which is treated as valid. This applies whether
or not Seamless SSO is enabled.

If an account still returns `1` after this, it is usually one of:

- an email alias, shared-mailbox alias, or distribution list rather than the
  account UPN,
- a mail contact (mail flows, but it has no Entra ID login),
- an account that exists only on-premises and is not synced to Entra ID,
- an account in a different tenant.

Check the actual UPN or try the tenant's `*.onmicrosoft.com` UPN.

## Password spray classification

Token responses are `json.loads`'d and mapped by AADSTS code / `access_token`.
Only outcomes that indicate the supplied password was accepted increment the
credential counter (for example a returned access token, or MFA-required codes
`50076` / `50079`). Codes such as `7000218` (missing client secret/assertion),
`53003` / `50158` (conditional access), and `50055` (expired password) are
reported but do **not** increment that counter. Unknown codes are printed and
also do not increment it.

Spray still uses the existing public client id and `graph.windows.net` resource
on the ROPC token endpoint. Replacing that endpoint is separate from fixing
mislabeled results; the classifier is what makes outcomes trustworthy.

## Usage

```bash
git clone https://github.com/dievus/oh365userfinder.git
cd oh365userfinder
pip3 install -r requirements.txt
python3 oh365userfinder.py -h
```

### Flags

```
-h, --help          Help
-d, --domain        Check whether a domain exists in Microsoft 365
-e, --email         Test a single email
-r, --read          Read emails from a file
-t, --timeout       Integer seconds to pause between successful requests
-w, --write         Write valid emails to a text file (once per run)
-c, --csv           Write results to CSV (once per run; overwrites)
-v, --verbose       Verbose output (never prints passwords)
-gs, --pwspray      Password spray mode
-p, --password      Password (prefer OH365_PASSWORD or an interactive prompt)
-el, --elist        Email list for spray
-l, --lockout       Non-interactive lockout pause in minutes after 3 lockouts
--confirm-spray     Required confirmation before spray runs
```

Modes `-d`, `-e`, `-r`, and `-gs` are mutually exclusive.

### Examples

```bash
python3 oh365userfinder.py -d mayorsec.com
python3 oh365userfinder.py -e test@test.com -c result.csv
python3 oh365userfinder.py -r emails.txt -w valid.txt -t 30
python3 oh365userfinder.py -r emails.txt -c validemails.csv -t 30
OH365_PASSWORD='...' python3 oh365userfinder.py -gs --elist emails.txt --confirm-spray --lockout 5
```

## Notes

Microsoft can return unreliable results when throttling. Increase `-t` if needed.
Only use password spray against tenants you are authorized to test.

## Acknowledgements

Started as a Python 3 port of o365Creeper by Korey Mckinley.
