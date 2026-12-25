"""Build the local starter from reviewed files only, without walking the workspace."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "output/design-research-starter.zip"
FILES = (
    "monitor.py",
    "source_reader.py",
    "analysis_engine.py",
    "examples/architecture/__main__.py",
    "examples/architecture/README.md",
    "tests/test_analysis_engine.py",
    "tests/test_source_reader.py",
)
# Only ship the fictional originals, even if a researcher edited the sample in place.
FIXTURES = {
    "examples/architecture/sample/watch.json": "40d06c45cec044673269a694c92fe9eef012b6c34bdf3237d986dfe02031049c",
    "examples/architecture/sample/inbox/courtyard.md": "bb5f47ca4061df5950866837e8f279cd024a1a558efad54a844ede859f7d1b19",
    "examples/architecture/sample/inbox/riverside.md": "73aad3de36acb898b2476024ef7bc01fa336f7a6e591480b8c96281ce2646c1d",
}


def main():
    blocked = {"lark", "feishu", "app_secret", ".codex"}
    # Keep project-specific names out of the public repository.
    local_list = ROOT / ".state/pack-exclude.txt"
    if local_list.exists():
        blocked.update(line.strip().casefold() for line in local_list.read_text("utf-8").splitlines() if line.strip())
    data = BytesIO()
    with ZipFile(data, "w") as archive:
        for name in (*FILES, *FIXTURES):
            path = ROOT / name
            if path.resolve(strict=True) != path:
                raise ValueError(f"拒绝打包重定向路径 {name}")
            text = path.read_text(encoding="utf-8")
            if name in FIXTURES and sha256(text.encode()).hexdigest() != FIXTURES[name]:
                raise ValueError(f"样例已修改，停止打包 {name}")
            folded = text.casefold()
            if any(s in folded for s in blocked):
                raise ValueError(f"文件含内部标识，停止打包 {name}")
            if name == "examples/architecture/README.md":
                name = "README.md"
                text = text.replace("](sample", "](examples/architecture/sample").replace("](../../monitor.py)", "](monitor.py)")
            archive.writestr(ZipInfo(name), text.encode(), compress_type=ZIP_DEFLATED)
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_bytes(data.getvalue())
    print(OUTPUT)


if __name__ == "__main__":
    main()
