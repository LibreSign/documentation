# SPDX-FileCopyrightText: 2026 LibreCode coop and contributors
# SPDX-License-Identifier: CC-BY-3.0

"""Atomic Pages assembly: a version update cannot erase sibling versions."""
from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path

from versioning.build import legacy_redirects, redirect_html
from versioning.seo import apply_seo

ROOT = Path(__file__).resolve().parent.parent


def write_version_aliases(site: Path, catalog: dict) -> None:
    """Publish Nextcloud-style moving aliases without replacing pinned releases.

    GitHub Pages cannot issue server-side rewrite rules. Each HTML URL gets a
    small redirect to the real version so that nested links work in previews
    as well as production. Only the two OpenAPI JSON files are mirrored to
    support clients requesting the contract directly.
    """
    current = catalog.get("current_stable")
    if not isinstance(current, str) or not current.isdecimal() or current.startswith("0"):
        raise ValueError("Cannot create /stable/ without a published stable release")

    for alias, target in (("latest", "main"), ("stable", current)):
        source = site / target
        if not (source / "index.html").is_file():
            raise ValueError(f"Missing version for /{alias}/: {target}")
        destination = site / alias
        if destination.is_symlink():
            raise ValueError(f"Unsafe alias destination: {alias}")
        if destination.exists():
            shutil.rmtree(destination)
        for page in source.rglob("*.html"):
            relative = page.relative_to(source)
            redirect = destination / relative
            redirect.parent.mkdir(parents=True, exist_ok=True)
            redirect.write_text(
                redirect_html(f"/{target}/{relative.as_posix()}"),
                encoding="utf-8",
            )
        for filename in ("openapi.json", "openapi.provenance.json"):
            source_json = source / "developer_manual" / "api" / filename
            if source_json.is_file():
                target_json = destination / "developer_manual" / "api" / filename
                target_json.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source_json, target_json)


def assemble(built: Path, destination: Path, selected: str,
             existing: Path | None = None) -> dict:
    incoming = json.loads((built / "versions.json").read_text())
    if destination.exists():
        raise ValueError("Destination must not exist (assembly must be atomic)")
    if selected == "all":
        for entry in incoming["versions"]:
            if not (built / entry["slug"] / "index.html").is_file():
                raise ValueError(f"Missing built version: {entry['slug']}")
        shutil.copytree(built, destination)
        output_catalog = incoming
    else:
        if existing is None or not (existing / "versions.json").is_file():
            raise ValueError("Partial publication requires existing versioned Pages")
        current = json.loads((existing / "versions.json").read_text())
        old_versions = {e["slug"]: e for e in current["versions"]}
        new_versions = {e["slug"]: e for e in incoming["versions"]}
        if selected not in new_versions:
            raise ValueError(f"Unknown requested version: {selected}")
        if not (built / selected / "index.html").is_file():
            raise ValueError(f"Selected version was not built: {selected}")
        for slug in old_versions:
            if not (existing / slug / "index.html").is_file():
                raise ValueError(f"Existing Pages release is missing: {slug}")
        shutil.copytree(existing, destination,
                        ignore=shutil.ignore_patterns(".git"))
        shutil.rmtree(destination / selected, ignore_errors=True)
        shutil.copytree(built / selected, destination / selected)
        old_versions[selected] = new_versions[selected]
        entries = sorted(old_versions.values(), key=lambda v:
                         (v["slug"] != "main", -(int(v["slug"]) if v["slug"] != "main" else 0)))
        stable = [e for e in entries if e["slug"] != "main" and e["status"] != "eol"]
        latest = max(stable, key=lambda v: int(v["slug"]), default=None)
        for entry in entries:
            if entry["status"] in ("current", "previous"):
                entry["status"] = (
                    "current" if latest is not None and
                    entry["slug"] == latest["slug"] else "previous"
                )
        output_catalog = {**incoming, "versions": entries,
                          "current_stable": latest["slug"] if latest else None}
        (destination / "versions.json").write_text(
            json.dumps(output_catalog, indent=2) + "\n", encoding="utf-8"
        )
        for filename in ("home.css", "ecosystem-nav.css", "ecosystem-footer.css", "ecosystem-nav.js", "scroll-navigation.js", "home-theme.js", "logo.png"):
            candidate = built / filename
            if candidate.is_file():
                shutil.copy2(candidate, destination / filename)
        legacy_redirects(destination, output_catalog["current_stable"])
    write_version_aliases(destination, output_catalog)
    (destination / "CNAME").write_text("docs.libresign.coop\n", encoding="utf-8")
    (destination / ".nojekyll").touch()
    apply_seo(destination, output_catalog, preview=bool(os.environ.get("LIBRESIGN_PREVIEW_PR")))
    return output_catalog


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--built", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--existing", type=Path)
    parser.add_argument("--version", default="all")
    args = parser.parse_args()
    assemble(args.built, args.destination, args.version, args.existing)


if __name__ == "__main__":
    main()
