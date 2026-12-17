"""Register RelayVault in existing client configs. Preserve backups beside originals."""
import json
import os
import shutil
import sys
import time
from pathlib import Path
import tomlkit

home = Path.home()
script = str(Path(__file__).with_name("server.py").resolve())
cmd = [sys.executable, script]
targets = {
    "codex": Path(os.getenv("CODEX_HOME", home / ".codex")) / "config.toml",
    "antigravity": home / ".gemini/config/mcp_config.json",
    "opencode": home / ".config/opencode/opencode.json",
}


def install(client, path):
    exists = path.exists()
    old = path.read_text("utf-8-sig") if exists else ""
    if client == "codex":
        doc = tomlkit.parse(old)
        if "mcp_servers" not in doc:
            doc.add("mcp_servers", tomlkit.table())
        group = doc["mcp_servers"]
        entry = dict(command=cmd[0], args=[script,client], tool_timeout_sec=600,
                     env_vars=["COMMANDCODE_API_KEY","RELAY_SUBQ"])
    else:
        doc = json.loads(old or "{}")
        if client == "opencode":
            mcp = doc.setdefault("mcp", {})
            group = mcp.get("servers", mcp)
            entry = dict(type="local", command=cmd+[client], enabled=True)
            if "servers" in mcp:
                entry.update(protocol="legacy",codemode=False,timeout={"execution":600000})
            else:
                entry["timeout"] = 600000
        else:
            group = doc.setdefault("mcpServers", {})
            entry = dict(command=cmd[0], args=[script,client])
    if "relayvault" in group:
        if client=="codex" and any(dict(group["relayvault"])==dict(entry,env_vars=[key,"RELAY_SUBQ"]) for key in ("SUBQ_API_KEY","OPENCODE_API_KEY")):
            del group["relayvault"]
        elif group["relayvault"] != entry:
            raise RuntimeError(f"Existing different relayvault entry in {path}")
        else:
            return
    group["relayvault"] = entry
    data = tomlkit.dumps(doc) if client=="codex" else json.dumps(doc,ensure_ascii=False,indent=2)+"\n"
    path.parent.mkdir(parents=True,exist_ok=True)
    if exists:
        shutil.copy2(path,path.with_name(path.name+f".relay-{time.time_ns()}.bak"))
    tmp = path.with_name(path.name+".relay.tmp")
    tmp.write_text(data,encoding="utf-8")
    tmp.replace(path)
    print("Registered",client)


if __name__=="__main__":
    for name in sys.argv[1:] or targets:
        install(name, targets[name])
