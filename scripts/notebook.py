"""Build a reviewable Colab notebook. Only tracked allowlisted files enter the payload."""

import base64
import hashlib
import io
import json
import subprocess
import zipfile
from pathlib import Path

allow = {
    "requirements-colab.txt",
    "requirements.txt",
    "configs/default.yaml",
    "configs/models.json",
    "data/eval/questions.jsonl",
    "data/manifest/mdn.json",
    "docs/EVALUATION_PLAN.md",
    "app.py",
}
entries = {}
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
    for name in sorted(
        subprocess.check_output(["git", "ls-files"], text=True).splitlines()
    ):
        if (
            name in allow
            or name == "tests/fixtures/recall-v1.json"
            or (
                name.startswith(("src/citelens/", "tests/"))
                and name.endswith((".py", ".css"))
            )
        ):
            p = Path(name)
            data = p.read_bytes()
            entries[name] = hashlib.sha256(data).hexdigest()
            z.writestr(
                zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)),
                data,
                compress_type=zipfile.ZIP_DEFLATED,
            )
assert allow <= entries.keys()
sha = hashlib.sha256(buf.getvalue()).hexdigest()
payload = base64.b64encode(buf.getvalue()).decode()
cells = []


def add(s, md=False):
    c = dict(
        cell_type="markdown" if md else "code",
        id=f"c{len(cells):03}",
        metadata={},
        source=s.splitlines(keepends=True),
    )
    if not md:
        c.update(execution_count=None, outputs=[])
    cells.append(c)


add(
    """# CiteLens · reproducible CPU study
Use Runtime → Run all. The default smoke profile verifies the English corpus and exercises retrieval. Set PROFILE to research for the full protocol. A repeated run on these labels is replication only. No paid compute or API key is needed. The quantized CPU backend leaves installed CUDA packages alone. Choose a free CPU runtime. Drive is opt-in for checkpoints. Keep this notebook and outputs private.

Includes modified excerpts from MDN contributors under [CC BY-SA 2.5](https://creativecommons.org/licenses/by-sa/2.5/). See the embedded manifest for individual attribution.""",
    True,
)
add("""PROFILE = "smoke" # @param ["smoke", "research"]
DRIVE = False # @param {type:"boolean"}
import os, sys, subprocess, shutil, platform
from pathlib import Path
assert PROFILE in {"smoke","research"}
assert (3,11)<=sys.version_info[:2]<=(3,12), "Select Python 3.11 or 3.12"
print(sys.version, platform.machine(), os.cpu_count(), shutil.disk_usage("."))
if shutil.which("nvidia-smi"):
    subprocess.run(["nvidia-smi","--query-gpu=name,memory.total","--format=csv"])
if DRIVE:
    from google.colab import drive
    drive.mount("/content/drive")
home=Path("/content/drive/MyDrive" if DRIVE else "/content" if Path("/content").exists() else ".").resolve()
""")
add("### Check the source snapshot before installation", True)
add(f'''import base64, hashlib, zipfile, io
blob=base64.b64decode("{payload}")
assert hashlib.sha256(blob).hexdigest()=="{sha}"
expected={entries!r}
root=home/"CiteLens-{sha[:12]}"
root.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(io.BytesIO(blob)) as z:
    assert sorted(z.namelist())==sorted(expected)
    for name in expected:
        data=z.read(name)
        assert hashlib.sha256(data).hexdigest()==expected[name]
        target=root/name
        assert root in target.resolve().parents
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(data)
(root/"results").mkdir(exist_ok=True)
print("Verified",len(expected),"files")''')
add("""env=dict(os.environ,PYTHONPATH=str(root/"src"),OMP_NUM_THREADS="2",OPENBLAS_NUM_THREADS="1")
def run(*args):
    subprocess.run([sys.executable,"-m",*args],env=env,cwd=root,check=True)
run("pip","install","-q","-r","requirements-colab.txt")
run("pytest","-q","tests/test_docs.py","tests/test_retrieval.py")
run("citelens","fetch")
run("citelens","verify-corpus")
run("citelens","smoke")
print("Smoke passed. This is not a benchmark result.")""")
add("### Development grid and reader calibration", True)
add("""if PROFILE=="research":
    run("citelens","models")
    run("citelens","index")
    run("citelens","dev")
    print((root/"results/freeze.json").read_text()[:350])""")
add("### Paired test, consistency checks, figure and archive", True)
add("""if PROFILE=="research":
    from IPython.display import SVG,display
    run("citelens","test")
    run("citelens","verify")
    run("citelens","export","CiteLens-results.zip")
    display(SVG(filename=str(root/"results/recall.svg")))
    print("Research complete, human review pending", root/"CiteLens-results.zip")
    if not DRIVE and "google.colab" in sys.modules:
        from google.colab import files
        files.download(str(root/"CiteLens-results.zip"))
else:
    print("Smoke complete. Research, test and export skipped.")""")
out = dict(
    cells=cells,
    metadata=dict(
        kernelspec=dict(display_name="Python 3", language="python", name="python3")
    ),
    nbformat=4,
    nbformat_minor=5,
)
Path("notebooks/CiteLens_Complete.ipynb").write_text(json.dumps(out, indent=1) + "\n")
