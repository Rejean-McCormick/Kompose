"""Deferred owner-catalog qualification. Requires KONTEXTE_ROOT explicitly."""
import json, os, unittest
from pathlib import Path
from kompose.education_plan import compile_education_plan, propose_resource_candidates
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
                suggestions=propose_resource_candidates(plan)
                self.assertNotIn("resources",plan)
                self.assertLessEqual(len(suggestions),len(plan["steps"]))
                steps={s["id"]:s for s in plan["steps"]}
                for c in suggestions:
                    self.assertEqual(c["status"],"teacher_review_required")
                    r=c["resource"]
                    self.assertIn(r["step_id"],steps)
                    if r["kind"]=="team":
                        self.assertIn(r["role"],plan["roles"])
                        self.assertNotEqual(r["role"],steps[r["step_id"]]["role"])
                    else:
                        self.assertEqual(r["kind"],"support")
