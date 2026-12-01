#!/usr/bin/env python3
import json, platform, os, sys, hashlib, subprocess
from pathlib import Path
import networkx, matplotlib
import psutil
HERE=Path(__file__).resolve().parent
def sha256(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()
try:
    revision=subprocess.check_output(
        ["git","rev-parse","HEAD"],cwd=HERE,stderr=subprocess.DEVNULL,text=True
    ).strip()
except Exception:
    revision=os.environ.get("CODE_REVISION","not-recorded")
info={
  "python":platform.python_version(),
  "python_implementation":platform.python_implementation(),
  "networkx":networkx.__version__,
  "matplotlib":matplotlib.__version__,
  "psutil":psutil.__version__,
  "platform":platform.platform(),
  "processor":platform.processor(),
  "machine":platform.machine(),
  "logical_cpu_count":os.cpu_count(),
  "physical_memory_bytes":psutil.virtual_memory().total,
  "code_revision":revision,
  "input_sha256":{
      "SPARTA_DATA.txt":sha256(HERE/"data"/"SPARTA_DATA.txt"),
      "starlink_leo_case.txt":sha256(HERE/"data"/"starlink_leo_case.txt"),
  },
}
out=HERE/"outputs"
out.mkdir(exist_ok=True)
(out/"runtime_environment.json").write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(info,ensure_ascii=False,indent=2))
