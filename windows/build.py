"""Reproducible inputs for an offline, per-user Windows installer. No personal folders."""
from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from subprocess import run
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import struct


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
VERSION = "1.2.0"
PYTHON = ("python-3.14.11-embed-amd64.zip", "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964")
NSIS = ("nsis-verified.zip", "ba63dffc4410ee89193e1cb5a41989991bd77c61068da17e3156d136b7b0b3d8")


def extract(package, folder):
    filename, expected = package
    path = OUT / filename
    if sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"校验未通过 {path.name}")
    with ZipFile(path) as z:
        z.extractall(folder)


def icon():
    # The same four planes as the workbench's mark.svg, in Windows DIB format.
    def pixel(x, y):
        if 2 <= x < 19:
            if 2+(19-x)*10/17 <= y < 14+(19-x)*10/17:
                return bytes.fromhex("52611dff")
            if 16+(19-x)*10/17 <= y < 38-(19-x)*10/17:
                return bytes.fromhex("373e11ff")
        if 21 <= x < 38:
            if 2+(x-21)*10/17 <= y < 14+(x-21)*10/17:
                return bytes.fromhex("91aa83ff")
            if 16+(x-21)*10/17 <= y < 38-(x-21)*10/17:
                return bytes.fromhex("507ed6ff")
        return b"\0"*4
    sizes = (16, 32, 48, 128, 256)
    entries = struct.pack("<HHH", 0, 1, len(sizes))
    images = b""
    for n in sizes:
        body = b"".join(pixel((x+.5)*40/n, (y+.5)*40/n)
                        for y in reversed(range(n)) for x in range(n))
        dib = struct.pack("<IiiHHIIiiII", 40,n,n*2,1,32,0,len(body),0,0,0,0)+body+bytes(((n+31)//32)*4*n)
        entries += struct.pack("<BBBBHHII", n%256,n%256,0,0,1,32,len(dib),6+16*len(sizes)+len(images))
        images += dib
    return entries+images


def build(temp):
    tools = temp / "tools"
    extract(NSIS, tools)
    compiler = tools / "nsis-3.13/bin/makensis.exe"
    runtime = temp / "runtime"
    extract(PYTHON, runtime)
    (runtime / "python314._pth").write_text("python314.zip\n.\n../app\n", "ascii")
    app = temp / "app"
    app.mkdir()
    copyfile(compiler.parents[1] / "COPYING", app / "NSIS-LICENSE.txt")
    for file in ("LICENSE", "monitor.py", "source_reader.py", "analysis_engine.py"):
        copyfile(ROOT / file, app / file)
    # Never package .state, user projects, environment settings, or a working directory dump.
    for pattern in ("*.py", "catalog.json", "publications.json", "briefs/*.json",
                    "static/*.html", "static/*.css", "static/*.js", "static/*.svg",
                    "static/plates/*.svg", "samples/sources.json", "samples/*.jpg", "samples/*.png"):
        for src in (ROOT / "studio").glob(pattern):
            dest = app / src.relative_to(ROOT)
            dest.parent.mkdir(exist_ok=True, parents=True)
            copyfile(src, dest)
    for script in ("launcher.nsi", "setup.nsi"):
        copyfile(ROOT / "windows" / script, temp / script)
    (temp / "atlas.ico").write_bytes(icon())
    run([compiler, "/V2", "/INPUTCHARSET", "UTF8", "launcher.nsi"], cwd=temp, check=True)
    paths = [temp / "CaseAtlas.exe", runtime, app, *runtime.rglob("*"), *app.rglob("*")]
    manifest = []
    for file in sorted(paths, key=lambda p: len(p.parts), reverse=True):
        command = "RMDir" if file.is_dir() else "Delete"
        manifest.append(f'{command} "$INSTDIR\\{file.relative_to(temp)}"')
    (temp / "installed-files.nsh").write_text("\n".join(manifest)+"\n", "utf-8-sig")
    run([runtime / "python.exe", "-X", "utf8", "-B", "-c",
         "from studio.desktop import launch; from studio.examples import STUDIES; assert len(STUDIES)==6"],
        cwd=temp, check=True)
    run([compiler, "/V2", "/INPUTCHARSET", "UTF8", f"/DVERSION={VERSION}", "setup.nsi"],
        cwd=temp, check=True)
    target = OUT / f"CaseAtlas-Setup-{VERSION}-x64.exe"
    digest = sha256(target.read_bytes()).hexdigest()
    target.with_suffix(".sha256").write_text(f"{digest}  {target.name}\n", "ascii")
    print(target, target.stat().st_size, digest)


if __name__ == "__main__":
    with TemporaryDirectory(dir=OUT) as work:
        build(Path(work))
