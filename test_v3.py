"""Run without arguments for offline tests. --live sends synthetic notes only."""
import os,sys,time,tempfile,subprocess
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
import lifecycle as life,brain,storage,worker

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp).resolve()
    project=root/"motor-test"
    project.mkdir()
    storage.DB=root/"test.sqlite"
    def event(kind,**opts):
        return life.handle("codex",dict(session_id="test",turn_id="1",cwd=str(project),hook_event_name=kind,**opts))
    event("UserPromptSubmit",prompt="Как починить автомобиль?")
    event("Stop",last_assistant_message="Ремонт машины завершён. Номер проверки RV720.")
    with closing(brain.init(storage.connect())) as db:
        with db: db.execute("UPDATE jobs SET due=0")
        assert db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]==1
        (project/"demo.py").write_text("def road(): pass")
        worker.index(db,str(project).casefold())
        assert db.execute("SELECT symbols FROM files").fetchone()[0]=="road"
        (project/"demo.py").write_text("def fixed(): pass")
        worker.index(db,str(project).casefold())
        assert db.execute("SELECT modified FROM files").fetchone()[0]>0
        scratch=root/"Documents"/"Codex"/"2026-12-18"/"new-chat"
        scratch.mkdir(parents=True)
        assert brain.resolve(db,str(scratch),"open motor-test")==str(project).casefold()
        other=root/"clone"/"motor-test"
        other.mkdir(parents=True)
        with db:
            db.execute("INSERT INTO notes(project,source,body,share) VALUES(?,?,?,1)",(str(other),"test","sample"))
        assert brain.resolve(db,str(scratch),"open motor-test")==str(scratch)
        with db:
            db.execute("DELETE FROM notes WHERE project=?",(str(other),))
            db.execute("UPDATE files SET modified=unixepoch()+20")
        assert '"code_changed_after_notes": [2, 1]' in brain.recall(db,str(project).casefold())
        if '--live' in sys.argv:
            proc=subprocess.Popen([sys.executable,'worker.py'],env=dict(os.environ,RELAY_DB=str(storage.DB)))
            try:
                for _ in range(120):
                    row=db.execute("SELECT summary FROM cards").fetchone()
                    if row and db.execute("SELECT count(*) FROM vectors").fetchone()[0]==2: break
                    time.sleep(1)
                print('Usage:',list(worker.total(db)),brain.get(db,'encoder'))
                assert row and 'RV720' in row[0],list(db.execute("SELECT status FROM calls"))
                assert brain.rank(db,str(project).casefold(),"ремонт транспорта")
                restored=life.handle("antigravity",dict(conversationId="test2",workspacePaths=[str(project)],hookEventName="SessionStart"))
                assert "Savant" in str(restored) and "RV720" in str(restored)
                print("PASS live worker -> Savant -> Antigravity and semantic search")
            finally:
                with db: brain.put(db,"stop",1)
                proc.wait(timeout=12)
        else:
            with patch.object(worker.gateway,'configured',return_value=True),patch.object(worker.gateway,'credential',return_value='mock'),patch.object(worker.httpx,'post') as post:
                with db: brain.put(db,'limit','0')
                worker.summarize(db)
                post.assert_not_called()
                with db: brain.put(db,'limit','0.25')
                post.return_value.is_success=True
                post.return_value.json.return_value={"choices":[{"message":{"content":None}}]}
                worker.summarize(db)
                assert brain.get(db,"retry","0")=="0"
                with db: db.execute("UPDATE jobs SET due=0")
                post.return_value.json.return_value={'choices' :[{'message':{'content':'Short summary'}}],'usage':{'prompt_tokens':200,'completion_tokens':20}}
                worker.summarize(db)
                restored=str(event("SessionStart"))
                assert "Short summary" in restored and "RV720" in restored
                with db: db.execute("DELETE FROM notes")
                assert not db.execute("SELECT COUNT(*) FROM cards").fetchone()[0]
                event("Stop",last_assistant_message="oc_sk_hidden")
                assert db.execute("SELECT COUNT(*) FROM notes").fetchone()[0]==0
                print('PASS budget, cards, deletion, secret filtering')
