"""Production imports, including imports inside functions. No graph library needed."""
import ast
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]


def dependencies():
    paths = [*ROOT.glob("*.py"), *(ROOT / "studio").glob("*.py")]
    graph = {path.stem: set() for path in paths}
    for path in paths:
        refs = graph[path.stem]
        for node in ast.walk(ast.parse(path.read_text("utf-8"))):
            if isinstance(node, ast.Import):
                refs.update(item.name.removeprefix("studio.") for item in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.module in (None, "studio"):
                    refs.update(item.name for item in node.names)
                else:
                    refs.add(node.module.removeprefix("studio."))
        refs.intersection_update(graph)
    return graph


def reachable(graph, start):
    seen = set()
    pending = list(graph[start])
    while pending:
        name = pending.pop()
        if name not in seen:
            seen.add(name)
            pending.extend(graph[name])
    return seen


class DependencyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = dependencies()

    def test_no_import_cycles(self):
        cyclic = sorted(name for name in self.graph if name in reachable(self.graph, name))
        self.assertEqual(cyclic, [])

    def test_offline_boundaries(self):
        core = {"matching", "media", "records", "batches", "memory", "analysis_engine"}
        for name in sorted(core):
            with self.subTest(module=name):
                self.assertEqual(reachable(self.graph, name) - core, set())
        # A saved topic and its Codex brief can be read without starting the
        # writer, loading search providers or opening the SQLite history.
        for name in ("workspace", "codex", "inbox", "export", "deliverables", "workbench"):
            with self.subTest(module=name):
                self.assertFalse(reachable(self.graph, name) & {
                    "service", "monitor", "source_reader", "discovery", "publishers",
                    "plates", "models", "tracking", "http_api", "http_client", "__main__",
                })

    def test_adapters_do_not_start_the_application(self):
        for name in ("storage", "tracking", "http_api", "models", "jobs", "portfolio", "examples", "showcase"):
            with self.subTest(module=name):
                self.assertFalse(reachable(self.graph, name) & {"service", "__main__", "desktop"})
        self.assertFalse(reachable(self.graph, "http_api") & {"workbench", "export", "jobs", "monitor"})
        self.assertEqual(self.graph["storage"], set())


if __name__ == "__main__":
    if sys.argv[1:] == ["--graph"]:
        graph = dependencies()
        print(f"{len(graph)} modules, {sum(map(len, graph.values()))} direct imports")
        for name, refs in sorted(graph.items()):
            print(f"{name} -> {', '.join(sorted(refs)) or '-'}")
    else:
        unittest.main()
