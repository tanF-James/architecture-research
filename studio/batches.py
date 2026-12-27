"""Selection batches live inside one topic. The active fields stay at the topic
root for the search planner, saved documents and existing Codex clients. Only
inactive batches carry a suspended selection. History never owns live lists.
"""
from time import time


FIELDS = ("draft", "seeds", "focus")


def blank():
    return dict(draft=[], seeds=[], focus="")


def append(p, name="", started=0):
    batch = dict(id=str(len(p["batches"]) + 1), name=name, started=started)
    p["batches"].append(batch)
    return batch


def prepare(p):
    """Recover unlabelled history at actual admissions, never at date boundaries."""
    if "batches" in p:
        return
    p["batches"] = []
    cases = {c["id"]: c for c in p["cases"]}
    current = None
    for row in p["rounds"]:
        if current is None:
            current = append(p, started=row["at"])
        row["batch"] = current["id"]
        if row["action"] == "refine":
            current["pending"] = dict(blank(), focus=row.get("focus", ""))
        elif row["action"] == "confirm":
            current.setdefault("pending", blank())
            for cid in row["ids"]:
                if cid in p["library"]:
                    cases[cid]["admittedIn"] = current["id"]
            current = None
    if current is None:
        current = append(p, started=p["created"] if not p["rounds"] else 0)
        if p["rounds"] and (p["draft"] or p["seeds"] or p["focus"]):
            current["legacy"] = True  # No start date was saved for an unfinished old draft.
    current.pop("pending", None)
    p["activeBatch"] = current["id"]


def get(p, key):
    for b in p["batches"]:
        if b["id"] == key:
            return b
    raise ValueError("未找到该课题的选案批次")


def check(p, data):
    if data.get("batchId", p["activeBatch"]) != p["activeBatch"]:
        raise ValueError("当前选案批次已切换，请刷新后核对再操作")


def selections(p):
    yield p
    for b in p.get("batches", []):
        if "pending" in b:
            yield b["pending"]


def switch(p, target):
    if p["activeBatch"] != target["id"]:
        current = get(p, p["activeBatch"])
        current["pending"] = {k: p[k] for k in FIELDS}
        p.update(target.pop("pending", blank()))
        p["activeBatch"] = target["id"]
    return target["id"]


def start(p, name=""):
    return switch(p, append(p, name, time()))


def touch(p, key):
    batch = get(p, key)
    if not batch["started"] and not batch.get("legacy"):
        batch["started"] = time()


def reconcile(p, ids, replacement=None):
    """Shared exclusions, admissions and merges affect all pending lists only."""
    drop = set(ids)
    for selection in selections(p):
        for field in ("draft", "seeds"):
            kept = []
            for cid in selection[field]:
                key = replacement if cid in drop else cid
                if key and key not in kept:
                    kept.append(key)
            selection[field] = kept


def record(p, action, ids):
    p["rounds"].append(dict(at=time(), action=action, ids=list(ids), focus=p["focus"],
                            question=p["question"], batch=p["activeBatch"]))


def admit(p, ids, *, finish):
    record(p, "confirm", ids)
    p["library"].extend(ids)
    admitted = set(ids)
    for c in p["cases"]:
        if c["id"] in admitted:
            c["admittedIn"] = p["activeBatch"]
    reconcile(p, ids)
    if finish and not p["draft"]:
        # The earlier shortlist remains in rounds, not preselected for re-admission.
        p["seeds"] = []
        # Don't date tomorrow's work today. Reuse an untouched next batch if
        # the user switched back to finish an earlier one.
        ready = next((b for b in reversed(p["batches"]) if not b["started"]
                      and not b.get("legacy") and b["id"] != p["activeBatch"]), None)
        switch(p, ready or append(p))
