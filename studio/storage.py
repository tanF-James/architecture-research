"""On-disk layout for the workbench and its read-only command-line clients."""
import json
from pathlib import Path


def write(path, content):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(content, "utf-8")
    tmp.replace(path)


def save(path, data):
    write(path, json.dumps(data, ensure_ascii=False, indent=2))


def load(path):
    return json.loads(path.read_text("utf-8"))


class ProjectStore:
    """Construction and all reads are side-effect free. Only Studio owns writes."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.registry = self.root / "designs.json"
        self.preferences = self.root / "preferences.json"

    def designs(self):
        return load(self.registry) if self.registry.is_file() else {}

    def save_designs(self, designs):
        save(self.registry, designs)

    def offline(self):
        return self.preferences.is_file() and load(self.preferences).get("offline") is True

    def save_offline(self, enabled):
        save(self.preferences, {"offline": enabled})

    def folder(self, pid):
        if not pid or pid in (".", "..") or Path(pid).name != pid:
            raise ValueError("课题编号无效")
        return self.root / pid

    def topic(self, pid):
        path = self.folder(pid) / "project.json"
        if not path.is_file():
            return None
        topic = load(path)
        if topic["id"] != pid:
            raise ValueError("课题目录与编号不一致")
        return topic

    def topics(self):
        for path in self.root.glob("*/project.json"):
            topic = self.topic(path.parent.name)
            if topic is not None:
                yield topic

    def save_topic(self, topic):
        save(self.folder(topic["id"]) / "project.json", topic)
