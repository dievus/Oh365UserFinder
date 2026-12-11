# Oh365 User Finder v1.2.0

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/M4M03Q2JN)

<p align="center">
  <img src="images/oh365userfinder1.jpg" alt="Oh365 User Finder" />
</p>

<p align="center">
  <strong>Find valid Microsoft 365 accounts and domains &mdash; fast, quiet, and lockout-safe.</strong>
</p>

Oh365UserFinder identifies valid Microsoft 365 accounts and domains without the
risk of account lockouts. It talks directly to the same `GetCredentialType`
endpoint the Microsoft login page uses, reads `IfExistsResult` from the JSON
response, and reports whether an account exists &mdash; no password attempts are
made during enumeration.

Version 1.2.0 makes those results trustworthy. It handles throttling instead of
guessing, treats passwordless and other-IDP accounts correctly, and classifies
ROPC password-spray responses by their actual AADSTS result instead of a
substring match.

> **Authorized testing only.** Only enumerate domains and accounts, or run a
> password spray, against tenants you have explicit permission to test.

## Why you'll like it

- **Lockout-safe enumeration** &mdash; validating accounts and domains never
  submits a password.
- **Domain validation built in** &mdash; check whether a domain is hosted in
  Microsoft 365 with `-d`.
- **Throttle aware** &mdash; throttled names are retried after a backoff, and
  the inter-request pause is not applied twice.
- **Trustworthy results** &mdash; validity comes from the parsed
  `IfExistsResult` value, not from string matching.
- **Accurate spray classification** &mdash; only outcomes that actually mean the
  password was accepted count as a valid credential.
- **Clean by default, detailed on demand** &mdash; use `-v` when you want the raw
  response details.
- **Easy exports** &mdash; write valid accounts to a text file or CSV for your
  report.

## What's new in 1.2.0

- Sends `IsOtherIdpSupported: true`, so passwordless and consumer accounts that
  live in another Microsoft identity provider return `5`
  (`ExistsInOtherMicrosoftIDP`) instead of a false `1` (`NotExist`).
- Determines validity from `IfExistsResult`; `DesktopSsoEnabled` is treated as
  tenant context and never overrides the per-user result.
- Adds JSON response classifiers, a shared HTTP client, and regression tests.
- Keeps raw enumeration details behind `-v`, while normal output stays clean.
- Retries throttled names after the backoff instead of aborting the run.

## Installation

```bash
git clone https://github.com/dievus/Oh365UserFinder.git
cd Oh365UserFinder
pip3 install -r requirements.txt
```

Then check that everything is wired up:

```bash
python3 oh365userfinder.py -h
```

## Usage

Modes `-d`, `-e`, `-r`, and `-gs` are mutually exclusive. Pick one per run.

### Flags

| Flag | Description |
|------|-------------|
| `-h`, `--help` | Show the help menu |
| `-d`, `--domain` | Check whether a domain exists in Microsoft 365 |
| `-e`, `--email` | Test a single email address |
| `-r`, `--read` | Read email addresses from a file |
| `-t`, `--timeout` | Integer seconds to pause between successful requests |
| `-w`, `--write` | Write valid emails to a text file (once per run) |
| `-c`, `--csv` | Write results to CSV (once per run; overwrites) |
| `-v`, `--verbose` | Verbose output (never prints passwords) |
| `-gs`, `--pwspray` | Password spray mode using the ROPC token endpoint |
| `-p`, `--password` | Password to test (prefer `OH365_PASSWORD` or the interactive prompt) |
| `-el`, `--elist` | Email list for password spray |
| `-l`, `--lockout` | Non-interactive lockout pause in minutes after three lockouts |
| `--confirm-spray` | Required confirmation before a password spray runs |

### Examples

#### Validate a domain in Microsoft 365

```bash
python3 oh365userfinder.py -d mayorsec.com
```

#### Validate a single email

```bash
python3 oh365userfinder.py -e test@test.com
```

#### Validate a list, write valid accounts to a file, and pause between requests

```bash
python3 oh365userfinder.py -r emails.txt -w valid.txt -t 30
```

#### Validate a list and write the results to CSV

```bash
python3 oh365userfinder.py -r emails.txt -c validemails.csv -t 30
```

#### Run a password spray

The password comes from the `OH365_PASSWORD` environment variable or an
interactive prompt. `--confirm-spray` is required.

```bash
OH365_PASSWORD='...' python3 oh365userfinder.py -gs --elist emails.txt --confirm-spray --lockout 5
```

### Example output

<p align="center">
  <img src="images/o365UserFinderscan.png" alt="Bulk email validation output" width="802" />
</p>

<p align="center">
  <img src="images/domainvalidation.png" alt="Domain validation output" width="1094" />
</p>

<p align="center">
  <em>Captured from early 1.x releases; the banner art and a few flags have changed since.</em>
</p>

## How it works

### `IfExistsResult`

The tool reads `IfExistsResult` from the JSON response (not from substring
matches):

| Value | Meaning | Treatment |
|------:|---------|-----------|
| 0 | Exists | Valid |
| 1 | NotExist | Invalid |
| 5 | ExistsInOtherMicrosoftIDP | Valid |
| 6 | ExistsInBothIDPs | Valid |

A `ThrottleStatus` of `1`/`2` (or `IfExistsResult` `2`) is treated as
throttling. The same email is retried after the backoff; the inter-request
`--timeout` pause is applied only after a non-throttled result.

### Desktop SSO (`DesktopSsoEnabled`)

`DesktopSsoEnabled` is a **tenant/domain capability flag** for Seamless SSO, not
a per-user login result. Microsoft returns it as `true` for both existing and
missing users in an SSO-enabled tenant, so it never overrides
`IfExistsResult`:

- `IfExistsResult` `0`/`5`/`6` + `DesktopSsoEnabled: true` &rarr; **valid**
- `IfExistsResult` `1` + `DesktopSsoEnabled: true` &rarr; **invalid**
- Only an unrecognized `IfExistsResult` is reported as `desktop_sso`
  (inconclusive).

### `IsOtherIdpSupported` (required)

The request sent to `GetCredentialType` must include `IsOtherIdpSupported: true`,
matching the real login page. Without it, Microsoft returns `IfExistsResult: 1`
("not found") for accounts whose credential lives in another Microsoft identity
provider, such as passwordless or consumer accounts &mdash; even though the
account exists. With it, those accounts correctly return `5`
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

Token responses are parsed as JSON and mapped by AADSTS code or the presence of
an `access_token`. Only outcomes that indicate the supplied password was
accepted increment the credential counter:

| Result | AADSTS code | Counts as a valid credential? |
|--------|-------------|:-----------------------------:|
| Access token returned | &mdash; | Yes |
| MFA required | `50076` / `50079` | Yes |
| Expired password | `50055` | No |
| Conditional access / external challenge | `50005` / `50158` / `53003` | No |
| Token request missing client secret/assertion | `7000218` | No |
| Invalid credentials | `50126` | No |
| Account not found | `50034` | No |
| Account locked / disabled | `50053` / `50057` | No |
| Unknown code | any other | No (printed for review) |

Spray still uses the existing public client id and `graph.windows.net` resource
on the ROPC token endpoint. Replacing that endpoint is separate from fixing
mislabeled results; the classifier is what makes outcomes trustworthy.

## Notes

Microsoft can return unreliable results when throttling. Increase `-t` if
needed. Password spray can lock accounts if too many incorrect attempts are
made, so confirm the client's lockout policy before testing.

## Acknowledgements

Started as a Python 3 port of o365Creeper by Korey Mckinley, and it quickly
spiraled into what it is now. Built and maintained by The Mayor.

If this tool saves you time, you can support development through
[Ko-fi](https://ko-fi.com/M4M03Q2JN).
