"""Offline checks for the curated cases and the scope of their evidence."""
from datetime import date
import json
from pathlib import Path
import unittest
from urllib.parse import urlsplit


CATALOG = Path(__file__).resolve().parents[1] / "studio" / "catalog.json"
PLATES = {"tainan", "bruhl", "musashino", "courtyard", "riverside", "campus", "community", "gym"}


class StudioCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads(CATALOG.read_text(encoding="utf-8"))
        cls.by_id = {case["id"]: case for case in cls.cases}

    def test_case_ids_and_display_fields(self):
        self.assertGreaterEqual(len(self.cases), 8)
        self.assertEqual(len(self.by_id), len(self.cases))
        self.assertEqual(list(self.by_id)[:6], ["tainan", "bruhl", "musashino", "qingdao", "clifton", "uri"])
        for key, case in self.by_id.items():
            with self.subTest(case=key):
                self.assertRegex(key, r"^[a-z][a-z0-9-]*$")
                self.assertIn(case["plate"], PLATES)
                for field in ("name", "city", "category", "summary", "route", "access", "notes"):
                    self.assertTrue(case[field].strip(), field)
                for field in ("en", "architect", "year"):
                    self.assertIsInstance(case[field], str, field)
                tags = case["tags"]
                self.assertIsInstance(tags, list)
                self.assertTrue(3 <= len(tags) <= 5)
                self.assertEqual(len(tags), len(set(tags)))
                self.assertTrue(all(tag.strip() for tag in tags))

    def test_evidence_links_and_fields(self):
        urls = set()
        for key, case in self.by_id.items():
            minimum = 2 if key in {"tainan", "bruhl", "qingdao"} else 1
            self.assertGreaterEqual(len(case["sources"]), minimum, key)
            for source in case["sources"]:
                with self.subTest(case=key, source=source["label"]):
                    url = urlsplit(source["url"])
                    self.assertEqual(url.scheme, "https")
                    self.assertTrue(url.hostname)
                    self.assertIsNone(url.username)
                    self.assertNotIn(url, urls)
                    urls.add(url)
                    for field in ("label", "excerpt", "group"):
                        self.assertTrue(source[field].strip(), field)
                    self.assertIn(source["kind"], {"设计说明", "运营公告", "项目报道"})
                    self.assertIsInstance(source["date"], str)
                    if source["date"]:
                        self.assertEqual(date.fromisoformat(source["date"]).isoformat(), source["date"])
                    fields = source["fields"]
                    self.assertIsInstance(fields, list)
                    self.assertTrue(fields)
                    self.assertLessEqual(set(fields), {"route", "access", "summary"})

    def test_design_reprints_and_temporary_access(self):
        # Scope this check to the shared design text. Other reports can be independent.
        hosts = {"www.mecanoo.nl", "www.archdaily.com", "www.archiposition.com", "www.gooood.cn"}
        design = [s for s in self.by_id["tainan"]["sources"] if urlsplit(s["url"]).hostname in hosts]
        self.assertEqual({urlsplit(s["url"]).hostname for s in design}, hosts)
        self.assertEqual(len({s["group"] for s in design}), 1)
        self.assertTrue(all("access" not in s["fields"] for s in design))

        notices = {s["date"]: s for s in self.by_id["qingdao"]["sources"]}
        repair, holiday = notices["2025-11-15"], notices["2026-09-20"]
        self.assertNotEqual(repair["group"], holiday["group"])
        self.assertIn("route", repair["fields"])
        self.assertIn("access", holiday["fields"])
        self.assertNotIn("route", holiday["fields"])
