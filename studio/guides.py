"""Resolve optional showcase reading guides for the response only."""
import json
from pathlib import Path

from . import publishers


BRIEFS = Path(__file__).with_name("briefs")
# Freshly seeded cases can share media dictionaries with the index.
PLATE_LINKS = {(a["url"], m["id"]): (m["url"], m["preview"])
               for a in publishers.INDEX for m in a["media"]}
# Existing showcases have random IDs. Match the original commission and question
# from showcase.seed, then require the two saved publication records as well.
TOPICS = {
    "hospital": ("示例 · 南区综合医院", "医院流线分析", "医生、病人、救护车与紧急逃生四类路径，哪些能从资料中确认？", "hotel"),
    "hotel": ("示例 · 湖滨宾馆", "落客前庭与大堂", "从入口前场到门厅，如何让人感到开敞？", "museum"),
    "museum": ("示例 · 滨水博物馆", "前广场与入馆", "如何让参观者从城市广场自然抵达展厅？", "hotel"),
}


def _text(row, field):
    value = row[field]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(field)
    return value


def _case(p, row):
    article = publishers.BY_URL[row["source"]]
    primary = article.get("paired", article["url"])
    case, = [c for c in p["cases"] if c["id"] in p["library"] and not c["parent"]
             and c["origin"] == "索引"
             and {primary, article["url"]} <= {s["url"] for s in c["sources"]}]
    if row["name"] != article["title"] or row["name"] != case["name"]:
        raise ValueError("case")
    plates = []
    for item in row["plates"]:
        (source, media), = [(s, m) for s in case["sources"] for m in s.get("media", [])
                            if m["id"] == item["id"]]
        publication = publishers.BY_URL[source["url"]]
        if (publication.get("paired", publication["url"]) != primary
                or PLATE_LINKS[source["url"], media["id"]] != (media["url"], media["preview"])):
            raise ValueError("plate")
        plates.append(dict(id=media["id"], source=source["url"], url=media["url"],
                           preview=media["preview"], check=_text(item, "check")))
    if not 2 <= len(plates) <= 3 or len({m["id"] for m in plates}) != len(plates):
        raise ValueError("plates")
    return dict(id=case["id"], name=case["name"], source=article["url"], plates=plates,
                finding=_text(row, "finding"), locator=_text(row, "locator"), gap=_text(row, "gap"))


def _bind(key, projects, designs):
    design, topic, question, target = TOPICS[key]
    try:
        p, = [p for p in projects.values() if p["name"] == topic and p["question"] == question
              and designs[p["design"]]["name"] == design]
        data = json.loads((BRIEFS / (key + ".json")).read_text("utf-8-sig"))
        if data["id"] != key or data["topic"] != topic or data["bridge"]["to"] != target:
            return None
        first, second = data["cases"]
        cases = [_case(p, first), _case(p, second)]
        if cases[0]["id"] != cases[1]["id"]:
            return dict(id=key, project=p["id"], topic=topic, question=_text(data, "question"),
                        cases=cases, bridge=dict(to=target, question=_text(data["bridge"], "question")))
    except (OSError, ValueError, KeyError, IndexError, TypeError, RecursionError):
        # An incomplete draft or an edited library must not break the workspace.
        return None


def for_topic(p, projects, designs):
    for key, (_, topic, _, target) in TOPICS.items():
        if p["name"] != topic:
            continue
        guide = _bind(key, projects, designs)
        if guide and guide["project"] == p["id"]:
            other = _bind(target, projects, designs)
            if other:
                guide["bridge"].update(project=other["project"], topic=other["topic"])
            return guide
