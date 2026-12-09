# SPDX-FileCopyrightText: 2026 LibreCode coop and contributors
# SPDX-License-Identifier: CC-BY-3.0

"""Regression tests for safe multiversion publishing and OpenAPI provenance."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from versioning.catalog import discover, manifest_info, operations, sha256
from versioning.build import legacy_redirects, redirect_html, version_overview
from versioning.publish import assemble, write_version_aliases
from versioning.verify import inspect_links, verify_site, verify_version_aliases


def sample_spec(path: str) -> bytes:
    return json.dumps({
        "openapi": "3.0.3", "info": {"title": "LibreSign", "version": "1.0.0"},
        "paths": {path: {"get": {"responses": {"200": {"description": "ok"}}}}},
    }).encode()


def info(version: str, nc: int) -> bytes:
    return (f'<info><version>{version}</version><dependencies>'
            f'<nextcloud min-version="{nc}" max-version="{nc}"/>'
            '</dependencies></info>').encode()


class CatalogTests(unittest.TestCase):
    def test_future_line_comes_from_manifest(self):
        refs = {
            "main": "a" * 40,
            "stable33": "b" * 40, "stable34": "c" * 40,
            "stable35": "d" * 40, "stable36": "e" * 40,
        }
        data = {
            ("a" * 40, "appinfo/info.xml"): info("16.0.0-dev.2", 36),
            ("b" * 40, "appinfo/info.xml"): info("13.4.9", 33),
            ("c" * 40, "appinfo/info.xml"): info("14.2.9", 34),
            ("d" * 40, "appinfo/info.xml"): info("15.0.12", 35),
            ("e" * 40, "appinfo/info.xml"): info("16.0.0", 36),
        }
        for commit in refs.values():
            data[commit, "openapi.json"] = sample_spec("/" + commit[0])
        result, contracts = discover({"minimum_nextcloud": 33},
                                     refs, lambda sha, path: data[sha, path])
        self.assertEqual(result["current_stable"], "16")
        self.assertEqual([v["slug"] for v in result["versions"]],
                         ["main", "16", "15", "14", "13"])
        self.assertEqual(contracts["13"], sample_spec("/b"))
        self.assertEqual(result["versions"][0]["status"], "development")

    def test_eol_comes_only_from_explicit_policy(self):
        refs = {"main": "a" * 40, "stable35": "b" * 40, "stable36": "c" * 40}
        data = {
            ("a" * 40, "appinfo/info.xml"): info("17.0.0-dev.1", 37),
            ("b" * 40, "appinfo/info.xml"): info("15.0.12", 35),
            ("c" * 40, "appinfo/info.xml"): info("16.0.0", 36),
        }
        for commit in refs.values():
            data[commit, "openapi.json"] = sample_spec("/only")
        policy = {"minimum_nextcloud": 33, "lifecycle": {
            "15": {"status": "eol", "eol_date": "2026-12-01"}}}
        result, _ = discover(policy, refs, lambda sha, path: data[sha, path])
        status = {v["slug"]: v["status"] for v in result["versions"]}
        self.assertEqual(status["15"], "eol")
        self.assertEqual(status["16"], "current")

    def test_manifest_and_branch_must_agree(self):
        refs = {"main": "a" * 40, "stable35": "b" * 40}
        def retrieve(sha, path):
            if path == "openapi.json":
                return sample_spec("/okay")
            return info("15.0.1", 34) if sha == "b"*40 else info("16.0.0-dev.1", 36)
        with self.assertRaisesRegex(ValueError, "does not match"):
            discover({"minimum_nextcloud": 33}, refs, retrieve)


class PublicationTests(unittest.TestCase):
    def test_moving_aliases_cover_deep_links_openapi_and_preview_prefix(self):
        catalog = {"current_stable": "15"}
        with tempfile.TemporaryDirectory() as temp, patch.dict("os.environ", {
            "LIBRESIGN_DOC_BASE_PATH": "/site-preview/docs-preview/pr-149"
        }):
            site = Path(temp)
            for slug in ("main", "15"):
                (site / slug / "index.html").parent.mkdir(parents=True)
                (site / slug / "index.html").write_text(slug)
                api = site / slug / "developer_manual/api"
                api.mkdir(parents=True)
                (api / "openapi.html").write_text("API")
                (api / "openapi.json").write_text('{"pinned": "' + slug + '"}')
                (api / "openapi.provenance.json").write_text('{"branch": "' + slug + '"}')
            write_version_aliases(site, catalog)
            self.assertEqual(verify_version_aliases(site, catalog), [])
            alias = site / "stable/developer_manual/api/openapi.html"
            self.assertIn('name="robots" content="noindex,follow"', alias.read_text())
            alias.write_text(alias.read_text().replace('<meta name="robots" content="noindex,follow" />', ""))
            self.assertTrue(any("Indexable /stable/ redirect" in error
                                for error in verify_version_aliases(site, catalog)))
            write_version_aliases(site, catalog)
            self.assertIn("url=/site-preview/docs-preview/pr-149/main/developer_manual/api/openapi.html",
                          (site / "latest/developer_manual/api/openapi.html").read_text())
            self.assertIn("url=/site-preview/docs-preview/pr-149/15/developer_manual/api/openapi.html",
                          (site / "stable/developer_manual/api/openapi.html").read_text())
            self.assertIn("location.search",
                          (site / "latest/developer_manual/api/openapi.html").read_text())
            self.assertEqual(
                (site / "stable/developer_manual/api/openapi.json").read_bytes(),
                (site / "15/developer_manual/api/openapi.json").read_bytes(),
            )
            (site / "stable/developer_manual/api/openapi.html").unlink()
            self.assertTrue(verify_version_aliases(site, catalog))

    def test_partial_publish_refreshes_stable_alias_after_new_release(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            old, new, output = (root / "old", root / "new", root / "output")
            entries = [
                {"slug": "main", "status": "development"},
                {"slug": "15", "status": "current"},
                {"slug": "14", "status": "previous"},
            ]
            old.mkdir()
            new.mkdir()
            (old / "versions.json").write_text(json.dumps({
                "versions": entries, "current_stable": "15",
            }))
            (new / "versions.json").write_text(json.dumps({
                "versions": entries + [{"slug": "16", "status": "current"}],
                "current_stable": "16",
            }))
            for slug in ("main", "15", "14"):
                page = old / slug / "index.html"
                page.parent.mkdir()
                page.write_text(slug)
            (old / "stable/index.html").parent.mkdir()
            (old / "stable/index.html").write_text("STALE")
            (new / "16/index.html").parent.mkdir()
            (new / "16/index.html").write_text("16")
            with patch("versioning.publish.legacy_redirects"), patch("versioning.publish.apply_seo"):
                result = assemble(new, output, "16", old)
            self.assertEqual(result["current_stable"], "16")
            # Preview deployments have a site prefix; the alias verifier checks
            # the full prefix and the matching versioned target.
            self.assertIn("/16/index.html", (output / "stable/index.html").read_text())
            self.assertIn("/main/index.html", (output / "latest/index.html").read_text())
            self.assertNotIn("STALE", (output / "stable/index.html").read_text())
            self.assertTrue((output / "14/index.html").exists())
            self.assertEqual(verify_version_aliases(output, result), [])

    def test_updating_15_preserves_existing_13_14_and_main(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            published, incoming, result = (
                folder / "published", folder / "incoming", folder / "result")
            for path in (published, incoming):
                path.mkdir()
            entries = [{"slug": str(v), "status": "current" if v == 15 else "previous",
                        "app_commit": "a" * 40} for v in (15,14,13)]
            entries.append({"slug": "main", "status": "development",
                            "app_commit": "m" * 40})
            catalog = {"schema": 1, "current_stable": "15", "versions": entries}
            (published / "versions.json").write_text(json.dumps(catalog))
            for slug in ("13", "14", "15", "main"):
                (published / slug).mkdir()
                (published / slug / "index.html").write_text(slug + "-original")
            (published / "13" / "saved.html").write_text("do-not-erase")
            updated = json.loads(json.dumps(catalog))
            updated["versions"][0]["app_commit"] = "b" * 40
            (incoming / "versions.json").write_text(json.dumps(updated))
            (incoming / "15").mkdir()
            (incoming / "15/index.html").write_text("15-updated")
            with patch("versioning.publish.legacy_redirects"), patch("versioning.publish.apply_seo"):
                result_catalog = assemble(incoming, result, "15", published)
            self.assertEqual((result / "13/saved.html").read_text(), "do-not-erase")
            self.assertEqual((result / "14/index.html").read_text(), "14-original")
            self.assertEqual((result / "main/index.html").read_text(), "main-original")
            self.assertEqual((result / "15/index.html").read_text(), "15-updated")
            by_slug = {entry["slug"]: entry for entry in result_catalog["versions"]}
            self.assertEqual(by_slug["14"]["app_commit"], "a"*40)
            self.assertEqual(by_slug["15"]["app_commit"], "b"*40)

    def test_partial_without_existing_pages_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            built = folder / "built"
            built.mkdir()
            (built / "versions.json").write_text(json.dumps({"versions": [
                {"slug": "15"}]}))
            with self.assertRaisesRegex(ValueError, "requires existing"):
                assemble(built, folder / "deploy", "15")

    def test_redirect_keeps_parameters_and_fragment(self):
        markup = redirect_html("/15/developer_manual/api/openapi.html")
        self.assertIn("location.search", markup)
        self.assertIn("location.hash", markup)
        self.assertIn('<meta name="robots" content="noindex,follow" />', markup)
        self.assertNotIn("/main/", markup)

    def test_preview_redirects_stay_under_isolated_origin(self):
        with patch.dict("os.environ", {
            "LIBRESIGN_DOC_BASE_PATH": "/site-preview/docs-preview/pr-126"
        }):
            markup = redirect_html("/15/user_manual/")
            self.assertIn(
                "/site-preview/docs-preview/pr-126/15/user_manual/", markup)
            self.assertNotIn("url=/15/user_manual/", markup)

    def test_preview_absolute_links_map_into_candidate_tree(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "15").mkdir()
            page = root / "15/index.html"
            page.write_text(
                '<a href="/site-preview/docs-preview/pr-126/15/help.html">Help</a>'
            )
            (root / "15/help.html").touch()
            with patch.dict("os.environ", {
                "LIBRESIGN_DOC_BASE_PATH": "/site-preview/docs-preview/pr-126"
            }):
                self.assertEqual(inspect_links(root, page), [])
                (root / "15/help.html").unlink()
                self.assertEqual(len(inspect_links(root, page)), 1)

    def test_homepage_lists_upcoming_first_and_identifies_oldest_stable(self):
        catalog = {
            "current_stable": "15",
            "versions": [
                {"slug": "main", "status": "development", "nextcloud_min": 36,
                 "nextcloud_max": 36},
                {"slug": "13", "status": "previous", "nextcloud_min": 33,
                 "nextcloud_max": 33},
                {"slug": "15", "status": "current", "nextcloud_min": 35,
                 "nextcloud_max": 35},
                {"slug": "14", "status": "previous", "nextcloud_min": 34,
                 "nextcloud_max": 34},
            ],
        }
        page = version_overview(catalog)
        positions = [page.index(f'data-version="{v}"')
                     for v in ("main", "15", "14", "13")]
        self.assertEqual(positions, sorted(positions))
        self.assertIn('href="15/developer_manual/"', page)
        self.assertIn('Latest stable release', page)
        self.assertIn('Upcoming release', page)
        self.assertIn('Oldest documented stable release', page)
        self.assertIn('Nextcloud 32', page)
        self.assertIn('No verified end-of-life manuals', page)
        self.assertNotIn('href="12/user_manual/"', page)
        self.assertNotIn('http-equiv="refresh"', page)

    def test_homepage_links_to_official_ecosystem_without_cloning_product_pages(self):
        catalog = {"current_stable": "15", "versions": [
            {"slug": "main", "status": "development", "nextcloud_min": 36,
             "nextcloud_max": 36},
            {"slug": "15", "status": "current", "nextcloud_min": 35,
             "nextcloud_max": 35}]}
        page = version_overview(catalog)
        self.assertIn('aria-label="LibreSign ecosystem"', page)
        self.assertIn('href="./"', page)
        self.assertEqual(page.count('class="libresign-nav-group"'), 4)
        self.assertEqual(page.count('class="libresign-nav-docs"'), 1)
        self.assertNotIn('class="brand-subtitle"', page)
        self.assertIn('class="libresign-nav-toggle"', page)
        self.assertIn('aria-controls="libresign-ecosystem-links"', page)
        self.assertIn('aria-label="Documentation source on GitHub"', page)
        self.assertIn("https://libresign.coop/features/", page)
        self.assertIn("https://libresign.coop/faq/", page)
        self.assertIn("https://libresign.coop/pricing/", page)
        self.assertIn("https://libresign.coop/contact-us/", page)
        self.assertIn("https://github.com/LibreSign/libresign/blob/main/CONTRIBUTING.md", page)
        self.assertIn("Request a quote", page)
        self.assertIn('href="ecosystem-nav.css"', page)
        self.assertIn('href="ecosystem-footer.css"', page)
        self.assertIn('src="ecosystem-nav.js"', page)
        self.assertIn('src="scroll-navigation.js"', page)
        self.assertIn('class="page-header libresign-scroll-header"', page)

    def test_shared_footer_uses_release_accurate_local_urls_and_official_links(self):
        catalog = {"current_stable": "15", "versions": [
            {"slug": "main", "status": "development", "nextcloud_min": 36,
             "nextcloud_max": 36},
            {"slug": "15", "status": "current", "nextcloud_min": 35,
             "nextcloud_max": 35}]}
        page = version_overview(catalog)
        self.assertEqual(page.count('class="libresign-site-footer"'), 1)
        self.assertIn('aria-label="Footer resources"', page)
        for path in ("user_manual/", "admin_manual/", "developer_manual/",
                     "lifecycle.html"):
            self.assertIn(f'href="15/{path}"', page)
        self.assertIn('src="./logo.png"', page)
        self.assertIn('href="https://libresign.coop/pricing/"', page)
        self.assertIn('href="https://librecode.coop/"', page)
        self.assertIn('CC BY 3.0', page)

    def test_footer_context_honors_isolated_preview_base_path(self):
        from versioning.sphinx_config import configure
        config = {"html_context": {}}
        env = {"LIBRESIGN_DOC_BASE_PATH": "/site-preview/docs-preview/pr-141",
               "LIBRESIGN_DOC_VERSION": "14",
               "LIBRESIGN_VERSION_CATALOG":
                   json.dumps({"current_stable": "15", "versions": []})}
        with patch.dict("os.environ", env):
            configure(config)
        context = config["html_context"]
        self.assertEqual(context["docs_home_href"],
                         "/site-preview/docs-preview/pr-141/")
        self.assertEqual(context["docs_stable_href"],
                         "/site-preview/docs-preview/pr-141/15/")
        self.assertIn("ecosystem-footer.css", config["html_css_files"])

    def test_homepage_loads_theme_before_css_and_exposes_accessible_toggle(self):
        catalog = {"current_stable": "15", "versions": [
            {"slug": "15", "status": "current", "nextcloud_min": 35,
             "nextcloud_max": 35}]}
        page = version_overview(catalog)
        self.assertIn('id="themeSwitcher"', page)
        self.assertIn('aria-label="Dark mode"', page)
        self.assertIn('aria-pressed="false" hidden', page)
        self.assertLess(page.index('src="home-theme.js"'),
                        page.index('href="home.css"'))

    def test_preview_review_link_is_valid_during_initial_site_verification(self):
        catalog = {"current_stable": "15", "versions": [
            {"slug": "15", "status": "current", "nextcloud_min": 35,
             "nextcloud_max": 35},
            {"slug": "main", "status": "development", "nextcloud_min": 36,
             "nextcloud_max": 36},
        ]}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "versions.json").write_text(json.dumps(catalog))
            (root / "15/index.html").parent.mkdir()
            (root / "15/index.html").write_text("Stable")
            (root / "main/index.html").parent.mkdir()
            (root / "main/index.html").write_text("Development")
            (root / "15/lifecycle.html").write_text("Lifecycle")
            for manual in ("user_manual", "admin_manual", "developer_manual"):
                for slug in ("15", "main"):
                    directory = root / slug / manual
                    directory.mkdir(parents=True, exist_ok=True)
                    (directory / "index.html").write_text("Manual")
            for filename in ("home.css", "home-theme.js", "ecosystem-nav.js", "scroll-navigation.js", "ecosystem-footer.css", "logo.png"):
                (root / filename).write_text("asset")
            with patch.dict("os.environ", {"LIBRESIGN_PREVIEW_PR": "127"}):
                legacy_redirects(root, "15", routes={})
                self.assertIn('href="_review/"', (root / "index.html").read_text())
            self.assertTrue((root / "_review/index.html").is_file())

    def test_production_does_not_create_review_page(self):
        catalog = {"current_stable": "15", "versions": [
            {"slug": "15", "status": "current", "nextcloud_min": 35,
             "nextcloud_max": 35},
        ]}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "versions.json").write_text(json.dumps(catalog))
            (root / "15/index.html").parent.mkdir()
            (root / "15/index.html").write_text("Stable")
            with patch.dict("os.environ", {"LIBRESIGN_PREVIEW_PR": ""}):
                legacy_redirects(root, "15", routes={})
            self.assertFalse((root / "_review/index.html").exists())
            self.assertNotIn('href="_review/"', (root / "index.html").read_text())

    def test_homepage_preview_uses_relative_links(self):
        catalog = {"current_stable": "15", "versions": [
            {"slug": "15", "status": "current", "nextcloud_min": 35,
             "nextcloud_max": 35}]}
        with patch.dict("os.environ", {"LIBRESIGN_PREVIEW_PR": "126",
                                    "LIBRESIGN_DOC_BASE_PATH": "/site-preview/docs-preview/pr-126"}):
            page = version_overview(catalog)
        self.assertIn("Pull request preview", page)
        self.assertIn('href="15/admin_manual/"', page)
        self.assertNotIn('href="/15/admin_manual/"', page)
        self.assertIn('href="_review/"', page)
        with patch.dict("os.environ", {"LIBRESIGN_PREVIEW_PR": ""}):
            public_page = version_overview(catalog)
        self.assertNotIn('href="_review/"', public_page)

    def test_local_link_verification(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "15").mkdir()
            page = root / "15/index.html"
            page.write_text('<a href="missing.html">Broken</a>')
            self.assertEqual(len(inspect_links(root, page)), 1)
            (root / "15/missing.html").touch()
            self.assertEqual(inspect_links(root, page), [])


if __name__ == "__main__":
    unittest.main()
