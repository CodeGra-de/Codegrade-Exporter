"""Command line entry point."""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path
from typing import Any

import codegrade
import httpx
from codegrade.errors import ApiResponseError
from codegrade.models.base_error import BaseError

from codegrade_exporter import __version__, fuzzy
from codegrade_exporter.exporter import (
    PARTS,
    AssignmentExporter,
    NotAvailable,
    Part,
    describe_error,
    export_directory,
    is_missing,
)
from codegrade_exporter.prompts import Choice, GoBack, confirm, select, select_many
from codegrade_exporter.settings import Settings
from codegrade_exporter.terminal import DIM, Spinner, error, setup, style, success, warn

DEFAULT_HOST = "https://app.codegra.de"
PASSWORD_HELP = "https://help.codegrade.com/faq/setting-up-a-password-for-my-account"
API_ERRORS = (BaseError, ApiResponseError, httpx.HTTPError)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="codegrade-exporter",
        description="Export CodeGrade assignments from the terminal.",
    )
    parser.add_argument("-t", "--tenant", metavar="NAME", help="university to log in to")
    parser.add_argument("-u", "--username", help="CodeGrade username")
    parser.add_argument(
        "-o",
        "--output",
        metavar="DIR",
        type=Path,
        default=Path(),
        help="where to create the export folder (default: current directory)",
    )
    parser.add_argument(
        "--host", default=DEFAULT_HOST, help="CodeGrade instance (default: %(default)s)"
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)
    if "://" not in args.host:
        args.host = f"https://{args.host}"
    if not args.host.startswith("https://"):
        parser.error("--host must use https")
    return args


def _subdomain(netloc: str) -> str:
    """Some universities have their own address, like tue.codegra.de. Most share app."""
    name = netloc.partition(".")[0]
    return "" if name == "app" else name


def tenant_choices(tenants: list[Any], last_used: str) -> list[Choice[Any]]:
    """Order tenants as CodeGrade does, but with the last used one first."""
    ordered = sorted(
        tenants, key=lambda t: (t.id != last_used, -t.order_category, fuzzy.fold(t.name))
    )
    return [
        Choice(
            tenant,
            tenant.name,
            detail="last used" if tenant.id == last_used else "",
            aliases=(tenant.abbreviated_name or "", _subdomain(tenant.netloc)),
        )
        for tenant in ordered
    ]


def choose_tenant(host: str, wanted: str | None, last_used: str) -> Any:
    with Spinner("Loading universities"), codegrade.Client(host) as client:
        tenants = list(client.tenant.get_all(page_size=100))

    if wanted:
        exact = [t for t in tenants if wanted == t.id or fuzzy.fold(wanted) == fuzzy.fold(t.name)]
        if len(exact) == 1:
            success(f"University: {exact[0].name}")
            return exact[0]
    if not tenants:
        raise SystemExit(f"No universities found on {host}")
    return select("University", tenant_choices(tenants, last_used), query=wanted or "")


def log_in(args: argparse.Namespace) -> codegrade.AuthenticatedClient:
    settings = Settings.load()
    tenant = choose_tenant(args.host, args.tenant, settings.tenant_id)
    if tenant.sso_provider_id:
        print(
            style(
                "This university uses single sign-on. You need a CodeGrade password to log in "
                f"here:\n{PASSWORD_HELP}",
                DIM,
            )
        )

    default = args.username or (settings.username if tenant.id == settings.tenant_id else "")
    ask_username = not args.username
    while True:
        username = default
        if ask_username:
            hint = f" {style(f'[{default}]', DIM)}" if default else ""
            username = input(f"Username{hint}: ").strip() or default
        if not username:
            continue
        password = getpass.getpass("Password: ")
        if not password:
            continue
        try:
            with Spinner("Logging in"):
                client = codegrade.login(
                    username=username, password=password, tenant=tenant.id, host=args.host
                )
        except BaseError as exc:
            error(describe_error(exc))
            default, ask_username = username, True
            continue
        Settings(tenant.id, username).save()
        success(f"Logged in as {username}")
        return client


def choose_course(client: codegrade.AuthenticatedClient) -> Any:
    with Spinner("Loading courses"):
        courses = list(client.course.get_all(page_size=50))
    if not courses:
        raise SystemExit("You are not enrolled in any courses.")
    courses.sort(key=lambda c: c.created_at, reverse=True)
    return select("Course", [Choice(c, c.name, f"{c.created_at:%b %Y}") for c in courses])


def choose_assignment(client: codegrade.AuthenticatedClient, course: Any) -> Any:
    with Spinner("Loading assignments"):
        assignments = list(client.course.get_assignments(course_id=course.id, page_size=50))
    if not assignments:
        warn(f"{course.name} has no assignments.")
        raise GoBack
    return select("Assignment", [Choice(a, a.name) for a in assignments])


def choose_export(client: codegrade.AuthenticatedClient) -> tuple[Any, list[Part]]:
    """Walk through the course, assignment and parts prompts, with Esc going back one step."""
    course = assignment = None
    while True:
        if course is None:
            course = choose_course(client)
        try:
            if assignment is None:
                assignment = choose_assignment(client, course)
        except GoBack:
            course = None
            continue
        try:
            return assignment, select_many("Export", [Choice(p, p.label, p.detail) for p in PARTS])
        except GoBack:
            assignment = None


def run_export(
    client: codegrade.AuthenticatedClient, assignment: Any, parts: list[Part], output: Path
) -> bool:
    """Export the parts one by one. Returns False if any of them failed."""
    directory = export_directory(output, assignment)
    exporter = AssignmentExporter(client, assignment.id, directory)
    count, failed = 0, False
    print()
    for part in parts:
        try:
            with Spinner(part.label):
                files = part.export(exporter)
        except Exception as exc:  # One broken part should not stop the others.
            if is_missing(exc):
                reason = str(exc) if isinstance(exc, NotAvailable) else "not found"
                print(style(f"- {part.label}: {reason}", DIM))
            else:
                failed = True
                error(f"{part.label}: {describe_error(exc)}")
            continue
        count += len(files)
        names = files[0].relative_to(directory) if len(files) == 1 else f"{len(files)} files"
        success(f"{part.label}: {names}")

    print()
    if count:
        print(f"Saved {count} file{'s' * (count != 1)} to {directory.resolve()}")
    else:
        print("Nothing was saved.")
    return not failed


def run(args: argparse.Namespace) -> int:
    ok = True
    with log_in(args) as client:
        while True:
            assignment, parts = choose_export(client)
            ok = run_export(client, assignment, parts, args.output) and ok
            print()
            if not confirm("Export another assignment?"):
                return 0 if ok else 1


def main() -> None:
    args = parse_args()
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit("codegrade-exporter is interactive and needs a terminal.")
    setup()
    try:
        sys.exit(run(args))
    except GoBack:
        sys.exit(0)
    except (KeyboardInterrupt, EOFError):
        print()
        sys.exit(130)
    except API_ERRORS as exc:
        error(describe_error(exc))
        sys.exit(1)
