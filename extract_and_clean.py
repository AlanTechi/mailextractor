#!/usr/bin/env python3
"""Extract and clean email addresses from pasted text (CLI)."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence, Set


EMAIL_RE = re.compile(
    r"[a-z0-9](?:[a-z0-9._%+-]*[a-z0-9])?@(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}",
    re.IGNORECASE,
)

JUNK_DOMAIN_EXACT = {
    "vtext.com",
    "vzwpix.com",
    "txt.att.net",
    "messaging.sprintpcs.com",
    "unsub.beehiiv.com",
    "mail.robly.com",
    "abuse.maropost.com",
}

JUNK_DOMAIN_PARTS = (
    "icontactmail",
    "beehiiv",
    "robly",
    "maropost",
    "carlabs-x",
    "convo.trulia",
)

JUNK_TLDS = {".pw", ".top", ".xyz", ".click", ".link", ".gq", ".ml", ".cf", ".tk"}

CONSUMER_DOMAINS = {
    "gmail.com",
    "googlemail.com",
    "yahoo.com",
    "yahoo.co.uk",
    "ymail.com",
    "rocketmail.com",
    "outlook.com",
    "hotmail.com",
    "hotmail.co.uk",
    "live.com",
    "msn.com",
    "icloud.com",
    "me.com",
    "mac.com",
    "aol.com",
    "aim.com",
    "protonmail.com",
    "proton.me",
    "pm.me",
    "gmx.com",
    "gmx.net",
    "mail.com",
    "zoho.com",
    "yandex.com",
    "yandex.ru",
    "fastmail.com",
    "hey.com",
    "duck.com",
    "tutanota.com",
    "tuta.io",
    "mailfence.com",
    "inbox.com",
    "comcast.net",
    "verizon.net",
    "att.net",
    "sbcglobal.net",
    "cox.net",
    "charter.net",
    "earthlink.net",
    "optonline.net",
    "rr.com",
    "nc.rr.com",
    "embarqmail.com",
    "netzero.net",
    "juno.com",
    "bellsouth.net",
    "frontier.com",
    "frontiernet.net",
    "btinternet.com",
    "sky.com",
    "virginmedia.com",
}

VALID_MULTI_TLDS = {
    "co.uk",
    "org.uk",
    "ac.uk",
    "gov.uk",
    "k12.nc.us",
    "nc.us",
}


@dataclass(frozen=True)
class EmailResult:
    email: str
    has_mx: Optional[bool] = None


def preprocess_text(text: str) -> str:
    t = text or ""
    t = re.sub(r"%0a", "\n", t, flags=re.I)
    t = re.sub(r"%0d", "\n", t, flags=re.I)
    t = t.replace("%20", " ")
    t = t.replace("<", " <").replace(">", "> ")
    t = re.sub(
        r"\.(com|org|net|edu|gov|mil|us|uk|io|app|de|co\.uk)(?=[a-z0-9._%+-]+@)",
        r".\1 ",
        t,
        flags=re.I,
    )
    t = re.sub(
        r"@([a-z0-9.-]+\.(?:com|org|net|edu|gov|us|uk|co\.uk|io|app))(?=[a-z][a-z0-9._%+-]*@)",
        r"@\1 ",
        t,
        flags=re.I,
    )
    return t


def extract_emails(text: str) -> List[str]:
    return EMAIL_RE.findall(preprocess_text(text))


def normalize_email(raw: str) -> str:
    e = raw.strip().strip(";,()[]{}<>\"'")
    return e.lower()


def domain_of(email: str) -> str:
    parts = email.split("@")
    return parts[1].strip().lower() if len(parts) > 1 else ""


def local_of(email: str) -> str:
    return email.split("@", 1)[0].lower() if "@" in email else ""


def has_valid_domain_structure(domain: str) -> bool:
    d = domain.lower()
    if not d or "." not in d:
        return False

    for multi in VALID_MULTI_TLDS:
        if d == multi or d.endswith("." + multi):
            return True

    parts = d.split(".")
    last = parts[-1]
    if not last or len(last) < 2:
        return False

    # Incomplete: info@boyodent.co (missing .uk)
    if last == "co" and not d.endswith(".co.uk"):
        return False

    return bool(re.match(r"^[a-z]{2,63}$", last, re.I))


def is_junk_domain(domain: str) -> bool:
    d = domain.lower()
    if d in JUNK_DOMAIN_EXACT:
        return True
    if any(part in d for part in JUNK_DOMAIN_PARTS):
        return True
    if any(d.endswith(tld) for tld in JUNK_TLDS):
        return True
    return False


def looks_like_tracking_local(local: str) -> bool:
    l = local.lower()
    if re.match(
        r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
        l,
    ):
        return True
    if re.match(r"^[0-9a-f-]{24,}$", l):
        return True
    if "+" in l and len(l) > 40:
        return True
    if re.match(r"^\d{10,}$", l):
        return True
    if re.search(r"abuse|unsub|bounce", l, re.I) and len(l) > 20:
        return True
    return False


def looks_like_bounce(email: str) -> bool:
    e = email.lower()
    local = local_of(e)
    domain = domain_of(e)

    if e.startswith("bounces+") or e.startswith("bounce+"):
        return True
    if "mailer-daemon" in e:
        return True
    if e.startswith("no-reply@") or e.startswith("noreply@"):
        return True
    if is_junk_domain(domain):
        return True
    if looks_like_tracking_local(local):
        return True
    if not has_valid_domain_structure(domain):
        return True
    return False


def is_valid_email(email: str) -> bool:
    if not email or "@" not in email:
        return False
    local, _, domain = email.partition("@")
    if not local or not domain or "." not in domain:
        return False
    return has_valid_domain_structure(domain)


def is_consumer_inbox(email: str) -> bool:
    domain = domain_of(email)
    if domain in CONSUMER_DOMAINS:
        return True
    if domain.startswith("yahoo."):
        return True
    if domain.startswith("hotmail."):
        return True
    if domain.startswith("live."):
        return True
    if domain.startswith("outlook."):
        return True
    if domain.endswith(".rr.com"):
        return True
    return False


def is_school_inbox(email: str) -> bool:
    domain = domain_of(email)
    if domain.endswith(".edu") or domain.endswith(".ac.uk"):
        return True
    if ".k12." in domain:
        return True
    if domain.endswith(".edu.au") or domain.endswith(".edu.sg"):
        return True
    return False


def is_blocked_gov(email: str) -> bool:
    domain = domain_of(email)
    if domain.endswith(".gov") or domain.endswith(".gov.uk"):
        return True
    if domain.endswith(".mil"):
        return True
    return False


def is_org_net_domain(email: str) -> bool:
    domain = domain_of(email)
    if domain.endswith(".org") or domain.endswith(".org.uk"):
        return True
    if domain.endswith(".net"):
        return True
    return False


def should_keep_email(email: str, include_org: bool = False) -> bool:
    if is_blocked_gov(email):
        return False
    if is_consumer_inbox(email) or is_school_inbox(email):
        return True
    if include_org and is_org_net_domain(email):
        return True
    return False


def iter_unique(items: Iterable[str]) -> List[str]:
    seen: Set[str] = set()
    out: List[str] = []
    for x in items:
        if x in seen:
            continue
        seen.add(x)
        out.append(x)
    return out


def domain_has_mx(domain: str) -> bool:
    try:
        import dns.resolver  # type: ignore
    except Exception as exc:
        raise RuntimeError("dnspython is not installed. Run: pip install dnspython") from exc

    resolver = dns.resolver.Resolver()
    resolver.lifetime = 5
    try:
        answers = resolver.resolve(domain, "MX")
        return len(list(answers)) > 0
    except Exception:
        return False


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Extract and clean email addresses from pasted text."
    )
    p.add_argument(
        "--input",
        "-i",
        help="Path to a text file. If omitted, read from stdin.",
    )
    p.add_argument(
        "--output",
        "-o",
        default=None,
        help="Output file path. Default: ./emails_clean.txt",
    )
    p.add_argument(
        "--remove-bounces",
        action="store_true",
        help="Remove bounce/tracking/SMS/junk addresses.",
    )
    p.add_argument(
        "--consumer-only",
        action="store_true",
        help="Keep only Gmail/Yahoo/Outlook/iCloud/AOL and similar consumer inboxes.",
    )
    p.add_argument(
        "--include-org",
        action="store_true",
        help="With --consumer-only, also keep .org and .net domains.",
    )
    p.add_argument(
        "--mx",
        action="store_true",
        help="Check whether each email's domain has MX records (requires dnspython).",
    )
    p.add_argument(
        "--mx-only",
        action="store_true",
        help="When --mx is set, only keep addresses whose domain has MX records.",
    )
    return p.parse_args(argv)


def main(argv: Sequence[str]) -> int:
    args = parse_args(argv)
    if args.input:
        with open(args.input, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()
    else:
        text = sys.stdin.read()

    raw_emails = [normalize_email(e) for e in extract_emails(text)]
    raw_emails = [e for e in raw_emails if e]

    norm_emails = [e for e in raw_emails if is_valid_email(e)]

    if args.remove_bounces:
        norm_emails = [e for e in norm_emails if not looks_like_bounce(e)]

    if args.consumer_only:
        norm_emails = [
            e for e in norm_emails if should_keep_email(e, include_org=args.include_org)
        ]

    norm_emails = iter_unique(norm_emails)

    results: List[EmailResult] = []
    if args.mx:
        for e in norm_emails:
            has_mx = domain_has_mx(domain_of(e))
            results.append(EmailResult(email=e, has_mx=has_mx))
        if args.mx_only:
            kept = {r.email for r in results if r.has_mx}
            norm_emails = [e for e in norm_emails if e in kept]
            results = [r for r in results if r.email in kept]
    else:
        results = [EmailResult(email=e) for e in norm_emails]

    out_path = args.output or "./emails_clean.txt"
    with open(out_path, "w", encoding="utf-8") as f:
        for e in norm_emails:
            f.write(e + "\n")

    print(f"Extracted: {len(raw_emails)}")
    print(f"Kept: {len(norm_emails)}")
    print(f"Removed: {max(0, len(raw_emails) - len(norm_emails))}")
    if args.mx:
        mx_yes = sum(1 for r in results if r.has_mx)
        mx_no = sum(1 for r in results if r.has_mx is False)
        print(f"MX has records: {mx_yes} | no MX: {mx_no}")
    print(f"Wrote: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
