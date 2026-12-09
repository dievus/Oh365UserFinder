#!/usr/bin/python3

import argparse
import getpass
import os
import sys
import textwrap
import time

from colorama import Fore, Style, init

from functions.enum import email_list, enum_domain, pwspray, single_email
from functions.general import banner, definitions
from functions.version import __version__


def options():
    opt_parser = argparse.ArgumentParser(
        prog="oh365userfinder.py",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent(
            f"""\
---Validate a Domain Name in O365---
python3 oh365userfinder.py -d mayorsec.com

---Validate a single email---
python3 oh365userfinder.py -e test@test.com

---Validate a list of emails and write to file---
python3 oh365userfinder.py -r testemails.txt -w valid.txt

---Validate a list of emails, write to file and pause between requests---
python3 oh365userfinder.py -r emails.txt -w validemails.txt -t 30

---Validate a list of emails and write to CSV---
python3 oh365userfinder.py -r emails.txt -c validemails.csv -t 30

---Password spray (requires --confirm-spray; password from prompt or OH365_PASSWORD)---
python3 oh365userfinder.py -gs --elist emails.txt --confirm-spray

---Password spray with lockout pause (minutes)---
python3 oh365userfinder.py -gs --elist emails.txt --confirm-spray --lockout 5

Version {__version__}
"""
        ),
    )

    mode = opt_parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("-d", "--domain", help="Validate if a domain exists")
    mode.add_argument(
        "-e", "--email", help="Runs oh365userfinder against a single email"
    )
    mode.add_argument("-r", "--read", help="Reads email addresses from a file")
    mode.add_argument(
        "-gs",
        "--pwspray",
        help="Password spray a list of accounts using the ROPC token endpoint",
        action="store_true",
    )

    opt_parser.add_argument(
        "-t",
        "--timeout",
        type=int,
        help="Seconds to pause between successful requests (integer)",
    )
    opt_parser.add_argument("-w", "--write", help="Writes valid emails to a text file")
    opt_parser.add_argument(
        "-c", "--csv", help="Writes results to a CSV file (overwrites each run)"
    )
    opt_parser.add_argument(
        "-v", "--verbose", help="Prints output verbosely (never prints passwords)", action="store_true"
    )
    opt_parser.add_argument(
        "-l",
        "--lockout",
        type=int,
        help="Non-interactive lockout pause in minutes after three lockouts",
    )
    opt_parser.add_argument(
        "-p",
        "--password",
        help="Password to test (prefer OH365_PASSWORD env var or an interactive prompt)",
    )
    opt_parser.add_argument("-el", "--elist", help="Email list for password spray")
    opt_parser.add_argument(
        "--confirm-spray",
        action="store_true",
        help="Required confirmation flag before a password spray runs",
    )

    args = opt_parser.parse_args()

    if args.timeout is not None and args.timeout < 0:
        opt_parser.error("--timeout must be a non-negative integer")

    if args.pwspray:
        if not args.elist:
            opt_parser.error("password spray requires --elist")
        if not args.confirm_spray:
            opt_parser.error("password spray requires --confirm-spray")
        password = args.password or os.environ.get("OH365_PASSWORD")
        if not password:
            password = getpass.getpass("Password: ")
        if not password:
            opt_parser.error(
                "password spray requires a password via prompt, OH365_PASSWORD, or -p"
            )
        args.password = password

    return args


def main(args):
    info = Fore.YELLOW + Style.BRIGHT
    close = Style.RESET_ALL

    if args.timeout is not None:
        print(
            info
            + f"[info] Inter-request pause set to {args.timeout} seconds.\n"
            + close
        )

    print(
        Fore.YELLOW
        + Style.BRIGHT
        + f"\n[info] Starting Oh365 User Finder {__version__} at {time.ctime()}\n"
        + Style.RESET_ALL
    )

    if args.email is not None:
        single_email(args)
    elif args.read is not None:
        email_list(args)
    elif args.domain is not None:
        enum_domain(args)
    elif args.pwspray:
        pwspray(args)


def cli() -> None:
    try:
        init()
        definitions()
        args = options()
        banner()
        main(args)
    except KeyboardInterrupt:
        print("\nInterrupted. Goodbye!")
        sys.exit(130)


if __name__ == "__main__":
    cli()
