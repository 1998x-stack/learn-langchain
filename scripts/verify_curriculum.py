"""Validate lesson presence, source import boundaries, and release metadata."""
import ast
from pathlib import Path
import re
import tomllib

ROOT=Path(__file__).resolve().parents[1]

def verify():
    lessons=sorted(p for p in ROOT.iterdir() if p.is_dir() and re.match(r"^s\d\d_",p.name))
    assert [int(p.name[1:3]) for p in lessons]==list(range(1,25))
    for lesson in lessons:
        for name in ("README.md","README.zh.md","code.py","official.py","images/architecture.svg"):
            assert (lesson/name).is_file(),f"{lesson.name}: missing {name}"
    for phase in range(1,9):
        for group in ("architecture","upstream_analysis"):
            filename = "baseline.md" if phase == 1 and group == "upstream_analysis" else f"phase-{phase:02}.md"
            assert (ROOT/"docs"/group/filename).is_file(),f"missing {group} {phase}"
    for source in (ROOT/"mini_langchain").rglob("*.py"):
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
            names=([a.name for a in node.names] if isinstance(node,ast.Import) else
                   [node.module or ""] if isinstance(node,ast.ImportFrom) else [])
            assert not any(n.split(".")[0] in ("langchain","langchain_core","langgraph") for n in names),source
    project=tomllib.loads((ROOT/"pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["version"]=="1.0.0" and project["dependencies"]==[]
    assert "Planned |" not in (ROOT/"README.md").read_text(encoding="utf-8")
    return {"phases":8,"sessions":len(lessons),"version":project["version"],
            "mini_runtime_dependencies":len(project["dependencies"])}

if __name__=="__main__":
    import json
    print(json.dumps(verify()))
