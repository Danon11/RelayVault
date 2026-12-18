import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import lifecycle as life
import storage

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp).resolve()
    storage.DB=root/"rv.sqlite"
    life.HOME=root
    life.OC=root/"oc.sqlite"
    project=root/"тест проекта"
    project.mkdir()
    (project/".git").mkdir()
    common=dict(cwd=str(project),session_id="s1",turn_id="1")
    def codex(event, **extra):
        return life.handle("codex",dict(common,hook_event_name=event,**extra))
    def ag(event, **extra):
        return life.handle("antigravity",dict(conversationId="s2",workspacePaths=[str(project)],hookEventName=event,**extra))
    assert codex("SessionStart")=={}
    codex("UserPromptSubmit",prompt="проверить фары")
    for _ in range(2):
        codex("Stop",last_assistant_message="фары включены")
    text=ag("SessionStart")["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert text.count("фары включены")==1
    transcript=root/".gemini/antigravity/brain/s2/.system_generated/logs/transcript.jsonl"
    transcript.parent.mkdir(parents=True)
    transcript.write_text(json.dumps(dict(type="PLANNER_RESPONSE",content="проверено")),"utf-8")
    ag("Stop",lastUserInput="oc_sk_fake",transcriptPath=str(transcript.with_name("transcript_full.jsonl")))
    text=str(codex("SessionStart"))
    assert "проверено" in text and "oc_sk_" not in text
    assert not life.handle("codex",dict(common,cwd=str(root/"elsewhere"),hook_event_name="SessionStart"))
    with sqlite3.connect(life.OC) as db:
        db.executescript("""
        CREATE TABLE session_v2(id,directory,time_idle,time_busy,parent_id);
        CREATE TABLE session_message(id,session_id,seq,type,data);
        CREATE TABLE session_part(message_id,ordinal,type,data);
        INSERT INTO session_message VALUES ('m1','sid',1,'user','{"text":"question"}'),('m2','sid',2,'assistant','{"finish":"stop"}');
        INSERT INTO session_part VALUES ('m2',1,'reasoning','{"text":"HIDDEN"}'),('m2',2,'text','{"text":"OC_SUCCESS"}');
        """)
        db.execute("INSERT INTO session_v2 VALUES ('sid',?,?,0,NULL)",(str(project),int(time.time()*1000)+60000))
    db.close()
    (root/"index.mjs").write_bytes(Path("opencode.mjs").read_bytes())
    (root/"runtime.json").write_text(json.dumps([sys.executable,str(Path(life.__file__).resolve())]))
    (root/"check.mjs").write_text("""
import plugin from './index.mjs';
let done;
const finished = new Promise(resolve => { done = resolve; });
const original = globalThis.setTimeout;
globalThis.setTimeout = (fn, delay, ...args) => delay === 1800
  ? original(async () => { await fn(); done(); }, delay)
  : original(fn, delay, ...args);
let event={sessionID:'sid',system:[]};
await plugin.setup({session:{hook:async (_,fn)=>await fn(event)}});
if(!event.system[0].text.includes('проверено'))throw Error('missing context');
const deadline=original(()=>process.exit(2),15000); await finished; clearTimeout(deadline);
""",encoding="utf-8")
    subprocess.run(["node",str(root/"check.mjs")],check=True,
        env=dict(os.environ,RELAY_DB=str(storage.DB),RELAY_OC_DB=str(life.OC)))
    text=str(codex("SessionStart"))
    assert "OC_SUCCESS" in text and "HIDDEN" not in text
    (project/".relayvault-off").touch()
    assert not codex("SessionStart")
    print("PASS Codex -> Antigravity -> OpenCode plugin -> Codex; dedup, local filter, project isolation, opt-out")
