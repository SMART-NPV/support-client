#!/usr/bin/env python3
"""Decide which RustDesk version to build, and whether the result may be released.

Prints key=value lines for $GITHUB_OUTPUT. Reads GH_TOKEN, REQUESTED (a version, or empty
for the newest settled one), EVENT, and the settings that a release needs:
SIGNING, PUBLISH_ROLE and PUBLISH_BUCKET (empty until they are set up).
"""
import json
import os
import re
import subprocess
import time
from calendar import timegm

# RustDesk often fixes a release within days (1.5.5 came three days after 1.5.4), and a
# bad or hijacked release is usually found in the first days. A security fix that can't
# wait: run the workflow by hand with the version.
MIN_AGE_DAYS = 7
STABLE = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")


def gh(*args: str) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def number(version: str) -> tuple:
    return tuple(map(int, version.split(".")))


def newest(releases: list, min_age_days: int) -> str:
    settled_before = time.time() - min_age_days * 86400
    return max(
        (
            r["tag_name"]
            for r in releases
            if not r["prerelease"] and not r["draft"] and STABLE.fullmatch(r["tag_name"])
            and timegm(time.strptime(r["published_at"], "%Y-%m-%dT%H:%M:%SZ")) < settled_before
        ),
        key=number,
    )


def main() -> None:
    releases = json.loads(gh("api", "repos/rustdesk/rustdesk/releases?per_page=50"))
    released = [r["tag_name"] for r in json.loads(gh("api", "repos/{owner}/{repo}/releases?per_page=100")) if not r["draft"]]
    # Never older than what customers already get: a version released by hand, before its 7
    # days, stays.
    current = [tag.split("-")[0] for tag in released]
    upstream = os.environ["REQUESTED"] or max([newest(releases, MIN_AGE_DAYS), *current], key=number)
    if not STABLE.fullmatch(upstream):
        raise SystemExit(f"not a version: {upstream!r}")

    # What we add, without the README and the workflow: a change there needs no new client.
    ours = subprocess.run(
        ["git", "rev-parse", "HEAD:overlay", "HEAD:config", "HEAD:branding"],
        check=True, capture_output=True, text=True,
    ).stdout
    digest = subprocess.run(["git", "hash-object", "--stdin"], input=ours, check=True, capture_output=True, text=True).stdout
    tag = f"{upstream}-{digest[:8]}"

    can_release = all(os.environ[name] for name in ("SIGNING", "PUBLISH_ROLE", "PUBLISH_BUCKET"))
    event = os.environ["EVENT"]
    # The nightly run builds only what it can release. A push or a manual run builds anyway,
    # as a test. A pull request only checks that the changes apply: it can't sign.
    build = tag not in released and event != "pull_request" and (can_release or event != "schedule")
    release = build and can_release

    print(f"upstream={upstream}")
    print(f"newest={newest(releases, 0)}")
    print(f"tag={tag}")
    print(f"build={str(build).lower()}")
    print(f"release={str(release).lower()}")


if __name__ == "__main__":
    main()
