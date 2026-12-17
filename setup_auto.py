"""Install lifecycle integrations alongside existing user hooks."""
import json
import shutil
import sys
import time
from pathlib import Path
import install

base = Path(__file__).resolve().parent
runtime = [sys.executable,str(base/"lifecycle.py")]


def write(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if path.read_text("utf-8-sig")==data:
            return
        shutil.copy2(path,path.with_name(path.name+f".relay-{time.time_ns()}.bak"))
    temp=path.with_name(path.name+".relay.tmp")
    temp.write_text(data,encoding="utf-8")
    temp.replace(path)


def setup(client):
    folder=install.targets[client].parent
    if client=="opencode":
        dest=folder/"plugins/relayvault"
        write(dest/"runtime.json",json.dumps(runtime))
        write(dest/"index.mjs",(base/"opencode.mjs").read_text("utf-8-sig"))
        return
    path=folder/"hooks.json"
    doc=json.loads(path.read_text("utf-8-sig")) if path.exists() else {}
    command=' '.join(('"'+x+'"' if ' ' in x else x).replace(chr(92),'/') for x in runtime)+' '+client
    handler={"type":"command","command":command}
    if client=="codex":
        for event in ("SessionStart","UserPromptSubmit","Stop"):
            items=doc.setdefault("hooks",{}).setdefault(event,[])
            previous=' '.join('"'+x.replace(chr(92),'/')+'"' for x in runtime)+' '+client
            items[:]=[v for v in items if v!={"hooks":[{"type":"command","command":previous}]}]
            item={"hooks":[handler]}
            if item not in items:
                items.append(item)
    else:
        doc["relayvault"]={event:[handler] for event in ("SessionStart","Stop")}
    write(path,json.dumps(doc,ensure_ascii=False,indent=2)+"\n")


if __name__=="__main__":
    for client in sys.argv[1:] or install.targets:
        setup(client)
