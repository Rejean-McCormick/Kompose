"""Compile a private teacher review candidate from verified owner definitions.
No account selection, operational write, or permission grant is performed here.
"""
from __future__ import annotations
from .kontexte_preview import compile_preview

def compile_education_plan(mission: dict, roles: list[dict], catalog: dict, *, target_course_id: str | None = None) -> dict:
    preview = compile_preview(mission, roles, target_course_id=target_course_id)
    if catalog.get("format") != "kontexte.elastic-catalog/1":
        raise ValueError("Catalogue élastique non reconnu")
    extension = catalog["missions"][mission["id"]]
    if extension["source_version"] != mission["version"]:
        raise ValueError("Version de scénario modifiée : révision de la composition requise")
    step_ids = {s["id"] for s in preview["steps"]}
    role_ids = set(mission["roles"])
    for a in extension["activities"]:
        if a["step_id"] not in step_ids:
            raise ValueError("Atelier hors scénario")
    seen = set()
    for a in extension["offers"]:
        if a["id"] in seen or a["role"] not in role_ids or not a["after"] or not set(a["after"]) <= step_ids:
            raise ValueError("Défi hors scénario")
        if any(s["role"] != a["role"] for s in preview["steps"] if s["id"] in a["after"]):
            raise ValueError("Le défi dépend d’un autre rôle")
        seen.add(a["id"])
    # This object is confidential TEACHER input. Do not expose as the existing public preview.
    steps = [{**s, "validation": "human_review"} for s in preview["steps"]]
    fragments = [{"id": f["id"], "holder_role": f["holder_role"], "content": f["content"]["fr-CA"]} for f in mission.get("fragments", [])]
    return {"format":"koa.education-plan/1", "mission_id":mission["id"], "source_version":mission["version"],
            "title":mission["title"]["fr-CA"], "fiction":mission["fiction"]["fr-CA"], "pattern":extension["pattern"],
            "course_id":target_course_id, "roles":list(mission["roles"]), "steps":steps,
            "fragments":fragments, "joins":mission.get("joins", []),
            "activities":extension["activities"], "offers":extension["offers"],
            "help_enabled":extension["help"]["enabled"]}


def propose_resource_candidates(plan: dict, *, course_titles: dict[str, str] | None = None) -> list[dict]:
    """Teacher-only suggestions. Never copy private fragments or grant contact.
    At most one support / collaboration suggestion per step. Course titles
    are provenance cues in review only, not invented reference material.
    """
    by_id = {s["id"]: s for s in plan["steps"]}
    titles = course_titles or {}
    result = []
    for n, step in enumerate(plan["steps"], 1):
        other = next((by_id[d]["role"] for d in step["depends_on"]
                      if d in by_id and by_id[d]["role"] != step["role"]), None)
        common = {"id": f"proposal-{n}", "step_id": step["id"]}
        if other:
            resource = {**common, "kind": "team", "title": "Rôle partenaire",
                        "role": other, "text": "Demande une explication utile à ton activité, avec l’accord de l’enseignant."}
        elif plan["help_enabled"]:
            resource = {**common, "kind": "support", "title": "Personnel de soutien",
                        "text": "Décris ce qui te bloque et demande une piste, sans communiquer d’indice privé."}
        else:
            continue
        result.append({"resource": resource, "status": "teacher_review_required",
                       "curriculum_reference_titles": [titles[c] for c in step["curriculum_ids"] if c in titles]})
    return result
