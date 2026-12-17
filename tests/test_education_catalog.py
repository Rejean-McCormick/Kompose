"""Deferred owner-catalog qualification. Requires KONTEXTE_ROOT explicitly."""
import json, os, unittest
from pathlib import Path
from kompose.education_plan import compile_education_plan
class EducationCatalogTest(unittest.TestCase):
    def test_sources(self):
        path=os.environ.get("KONTEXTE_ROOT")
        if not path:self.skipTest("KONTEXTE_ROOT requis")
        root=Path(path)
        load=lambda p:json.loads(p.read_text(encoding="utf-8-sig"))
        cat=load(root/"data/elastic-catalog.json")
        roles=[load(p) for p in sorted((root/"data/roles").glob("*.json"))]
        missions=list((root/"data/missions").glob("*.json"))
        self.assertEqual(len(missions),len(cat["missions"]))
        for p in missions:
            with self.subTest(p=p.name):
                plan=compile_education_plan(load(p),roles,cat)
                self.assertTrue(plan["steps"])
                self.assertTrue(all(s["validation"]=="human_review" for s in plan["steps"]))
                self.assertTrue(all(o["kind"]=="challenge" for o in plan["offers"]))
