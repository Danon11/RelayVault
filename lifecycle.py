"""Low-latency, offline lifecycle hooks. Never import client transcripts wholesale."""
import hashlib
import json
import os
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import storage, brain, time, subprocess

HOME = Path.home()
OC = Path(os.getenv("RELAY_OC_DB", HOME / ".local/share/opencode/opencode.db"))
MARK = "[RelayVault"
SENSITIVE = re.compile(r"(?i)(?:парол[ья]|токен|ключ)\s*[:=]|(?:AKIA|AIza|xox[baprs]-|glpat-|gh[ousr]_)[\w-]{12,}|[\w-]{40,}|://[^/\s]+:[^/\s]+@")


def project(path):
    if not path or not Path(path).is_absolute():
        return None
    root = Path(path).resolve()
    root = next((p for p in (root,*root.parents) if (p/'.git').exists()),root)
    if root in (HOME,Path(root.anchor)) or (root/'.relayvault-off').exists():
        return None
    return os.path.normcase(str(root)).casefold()


def clean(text):
    if not isinstance(text,str) or MARK in text or storage.SECRET.search(text) or SENSITIVE.search(text):
        return ""
    return text.strip()[:5000]


def save(db, name, client, uid, user, reply):
    if brain.paused(db,name): return
    private=any(t and not clean(t) for t in (user,reply))
    user, reply = clean(user), clean(reply)
    if not user and not reply:
        return
    body = ("Запрос: "+user if user else "")+("\nОтвет: "+reply if reply else "")
    key = hashlib.sha256(json.dumps([name,client,uid,body]).encode()).hexdigest()
    with db:
        if db.execute("INSERT OR IGNORE INTO captured VALUES(?)",(key,)).rowcount:
            i=db.execute("INSERT INTO notes(project,source,body,share) VALUES(?,?,?,?)",(name,client,body,int(not private))).lastrowid
            if reply and not private:
                db.execute("INSERT INTO jobs(id,due) VALUES(?,?)",(i,int(time.time())+2))


recall=brain.recall


def antigravity_reply(data):
    sid=data.get("conversationId","")
    raw=data.get("transcriptPath") or ""
    if raw.startswith("file:"):
        from urllib.parse import urlparse
        from urllib.request import url2pathname
        raw=url2pathname(urlparse(raw).path)
    path=Path(raw).expanduser().resolve()
    if path.name=="transcript_full.jsonl":
        # Desktop exposes the full internal log. Read only the public conversation.
        path=path.with_name("transcript.jsonl").resolve()
    if not path.is_file() and re.fullmatch(r"[a-fA-F0-9-]{36}",sid):
        for d in ("antigravity","antigravity-ide","antigravity-cli"):
            candidate=HOME/".gemini"/d/"brain"/sid/".system_generated/logs/transcript.jsonl"
            if candidate.is_file():
                path=candidate.resolve()
                break
    if path.name!="transcript.jsonl" or not any(path.is_relative_to(HOME/".gemini"/d/"brain") for d in ("antigravity","antigravity-ide","antigravity-cli")) or not path.is_file():
        return ""
    with path.open("rb") as f:
        f.seek(max(0,path.stat().st_size-524288))
        for line in reversed(f.read().splitlines()):
            try:
                row=json.loads(line)
            except ValueError:
                continue
            if row.get("type")=="USER_INPUT":
                break
            if row.get("type")=="PLANNER_RESPONSE" and row.get("content"):
                return row["content"]
    return ""


def opencode(db,data):
    if not OC.exists():
        return {}
    sid=data["sessionID"]
    with closing(sqlite3.connect(OC.as_uri()+"?mode=ro",uri=True,timeout=1)) as src:
        session=src.execute("SELECT directory,time_idle,time_busy FROM session_v2 WHERE id=? AND parent_id IS NULL",(sid,)).fetchone()
        if not session or not (name:=project(session[0])):
            return {}
        if data.get("read"):
            row=src.execute("SELECT data FROM session_message WHERE session_id=? AND type='user' ORDER BY seq DESC LIMIT 1",(sid,)).fetchone()
            q=clean(json.loads(row[0]).get("text","")) if row else ""
            return {"text":recall(db,route(db,"opencode",sid,name,q),q)}
        if not session[1] or session[1]<data["since"] or (session[2] or 0)>session[1]:
            return {"wait":True}
        for mid,seq,raw in src.execute("SELECT id,seq,data FROM session_message WHERE session_id=? AND type='assistant' ORDER BY seq DESC LIMIT 3",(sid,)):
            if json.loads(raw).get("finish")!="stop":
                continue
            user=src.execute("SELECT data FROM session_message WHERE session_id=? AND type='user' AND seq<? ORDER BY seq DESC LIMIT 1",(sid,seq)).fetchone()
            text="\n".join(json.loads(r[0]).get("text","") for r in src.execute("SELECT data FROM session_part WHERE message_id=? AND type='text' ORDER BY ordinal",(mid,)))
            save(db,route(db,"opencode",sid,name,""),"opencode",mid,json.loads(user[0]).get("text","") if user else "",text)
            break
    return {}


def route(db,client,sid,name,q):
    k="session:"+client+":"+str(sid)
    assigned=brain.get(db,k)
    if assigned: return assigned
    resolved=brain.resolve(db,name,q)
    if resolved!=name:
        with db: brain.put(db,k,resolved)
    return resolved


def handle(client,data):
    with closing(storage.connect()) as db:
        db.execute("CREATE TABLE IF NOT EXISTS captured(digest TEXT PRIMARY KEY)")
        brain.init(db)
        with db:
            db.execute("INSERT OR REPLACE INTO events VALUES(?,unixepoch(),?)",(client,data.get("hookEventName") or data.get("hook_event_name") or ("context" if data.get("read") else "poll")))
        if brain.get(db,"pause")=="1": return {}
        if client=="opencode":
            return opencode(db,data)
        event=data.get("hook_event_name") or data.get("hookEventName")
        sid=data.get("session_id") or data.get("conversationId")
        if not sid or data.get("rootConversationId") not in (None,"",sid):
            return {}
        name=project((data.get("workspacePaths") or [data.get("cwd")])[0])
        if not name:
            return {}
        q=clean(data.get("prompt") or data.get("lastUserInput"))
        name=route(db,client,sid,name,q)
        if (Path(name)/".relayvault-off").exists(): return {}
        if event=="SessionStart":
            text=recall(db,name,q)
            if not text:
                return {}
            if client=="codex":
                return {"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":text}}
            return {"injectSteps":[{"systemMessage":{"systemMessage":text}}]}
        if event=="UserPromptSubmit":
            text=recall(db,name,q) if q else ""
            save(db,name,client,[sid,data.get("turn_id")],data.get("prompt"),"")
            if text: return {"hookSpecificOutput":{"hookEventName":event,"additionalContext":text}}
        if event=="Stop":
            if client=="codex":
                save(db,name,client,[sid,data.get("turn_id")],"",data.get("last_assistant_message"))
            else:
                reply=antigravity_reply(data)
                if not reply and not data.get("_retry") and __name__=="__main__":
                    # Some desktop builds flush the final text only after Stop returns.
                    payload={k:data[k] for k in ("cwd","workspacePaths","conversationId","lastUserInput","transcriptPath","hookEventName") if k in data}
                    payload["_retry"]=True
                    child=subprocess.Popen([sys.executable,__file__,"antigravity","late"],stdin=subprocess.PIPE,
                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                    child.stdin.write(json.dumps(payload).encode())
                    child.stdin.close()
                    return {}
                save(db,name,client,sid,data.get("lastUserInput"),reply)
    return {}


if __name__=="__main__":
    try:
        data=json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        if sys.argv[2:]==["late"]:
            for delay in (.4,1,2,4,6):
                time.sleep(delay)
                if antigravity_reply(data): break
        result=handle(sys.argv[1],data)
    except Exception as exc:
        print("RelayVault: "+type(exc).__name__,file=sys.stderr)
        result={}
    print(json.dumps(result))
