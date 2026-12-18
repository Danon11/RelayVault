use serde_json::{Value, json};
use std::{
    fs,
    io::Write,
    path::PathBuf,
    process::{Command, Stdio},
};
struct Profile(PathBuf);
impl Drop for Profile {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}
impl Profile {
    fn new(name: &str) -> Self {
        let root = std::env::temp_dir().join(format!("rv test {} {name}", std::process::id()));
        fs::create_dir(&root).unwrap();
        fs::create_dir(root.join(".git")).unwrap();
        Self(root)
    }
    fn run(&self, args: &[&str], v: Value) -> Value {
        let mut p = Command::new(env!("CARGO_BIN_EXE_relayvault"))
            .args(args)
            .env("USERPROFILE", self.0.join("profile"))
            .env("CODEX_HOME", self.0.join(".codex"))
            .env("LOCALAPPDATA", &self.0)
            .env("RELAY_DB", self.0.join("test.db"))
            .env("RELAY_OC_DB", self.0.join("oc.db"))
            .env("RELAY_SUBQ", "0")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .unwrap();
        writeln!(p.stdin.take().unwrap(), "{v}").unwrap();
        let o = p.wait_with_output().unwrap();
        assert!(o.status.success());
        if o.stdout.is_empty() {
            Value::Null
        } else {
            serde_json::from_slice(&o.stdout).unwrap()
        }
    }
}
#[test]
fn config_preserves_others_and_is_repeatable() {
    let p = Profile::new("config");
    let folder = p.0.join(".codex");
    fs::create_dir(&folder).unwrap();
    fs::write(
        folder.join("config.toml"),
        "[mcp_servers.other]\ncommand='keep'",
    )
    .unwrap();
    for _ in 0..2 {
        p.run(&["smoke"], json!({}));
    }
    let cfg = fs::read_to_string(folder.join("config.toml"))
        .unwrap()
        .parse::<toml_edit::DocumentMut>()
        .unwrap();
    assert_eq!(
        cfg["mcp_servers"]["other"]["command"].as_str(),
        Some("keep")
    );
    let hooks: Value =
        serde_json::from_slice(&fs::read(folder.join("hooks.json")).unwrap()).unwrap();
    for e in ["SessionStart", "Stop", "UserPromptSubmit"] {
        assert_eq!(hooks["hooks"][e].as_array().unwrap().len(), 1);
    }
    assert!(
        p.0.join("profile/.config/opencode/plugins/relayvault/index.mjs")
            .exists()
    );
    assert!(p.0.join("profile/.gemini/config/hooks.json").exists());
}
#[test]
fn lifecycle_round_trip() {
    let p = Profile::new("flow");
    for _ in 0..2 {
        p.run(&["hook","codex"],json!({"hook_event_name":"Stop","session_id":"a","cwd":p.0,"last_assistant_message":"Маркер Луна"}));
    }
    let ag = |event: &str| {
        p.run(
            &["hook", "antigravity"],
            json!({"hookEventName":event,"conversationId":"aaa","workspacePaths":[p.0]}),
        )
    };
    assert_eq!(ag("SessionStart").to_string().matches("Луна").count(), 1);
    let log =
        p.0.join("profile/.gemini/antigravity/brain/aaa/.system_generated/logs");
    fs::create_dir_all(&log).unwrap();
    fs::write(
        log.join("transcript.jsonl"),
        json!({"type":"PLANNER_RESPONSE","content":"Europa"}).to_string(),
    )
    .unwrap();
    ag("Stop");
    let db = rusqlite::Connection::open(p.0.join("oc.db")).unwrap();
    db.execute_batch("create table session_v2(id,directory,time_idle,time_busy,parent_id);create table session_message(id,session_id,type,seq,data);create table session_part(message_id,type,ordinal,data);insert into session_message values('m','s','assistant',1,'{\"finish\":\"stop\"}');insert into session_part values('m','text',1,'{\"text\":\"Mercury\"}');").unwrap();
    db.execute(
        "insert into session_v2 values('s',?,4,3,null)",
        [p.0.to_str().unwrap()],
    )
    .unwrap();
    let oc = |read| {
        p.run(
            &["hook", "opencode"],
            json!({"sessionID":"s","read":read,"since":2}),
        )
    };
    assert!(oc(true).to_string().contains("Europa"));
    oc(false);
    let start = || {
        p.run(
            &["hook", "codex"],
            json!({"hook_event_name":"SessionStart","session_id":"b","cwd":p.0}),
        )
    };
    assert!(start().to_string().contains("Mercury"));
    fs::write(p.0.join(".relayvault-off"), "").unwrap();
    assert_eq!(start(), json!({}));
}
#[test]
fn mcp_privacy() {
    let p = Profile::new("mcp");
    let rpc = |method: &str, params: Value| {
        p.run(
            &["mcp", "codex"],
            json!({"jsonrpc":"2.0","id":1,"method":method,"params":params}),
        )["result"]
            .clone()
    };
    assert_eq!(
        rpc("tools/list", json!({}))["tools"]
            .as_array()
            .unwrap()
            .len(),
        6
    );
    let call = |name: &str, args: Value| rpc("tools/call", json!({"name":name,"arguments":args}));
    assert_eq!(
        call(
            "relay_save",
            json!({"project":"a","body":"password=example"})
        )["isError"],
        true
    );
    assert!(
        call("relay_save", json!({"project":"a","body":"hello"}))
            .to_string()
            .contains("Saved")
    );
    assert!(
        call(
            "relay_savant",
            json!({"project":"a","note_ids":[1],"question":"which?"})
        )
        .to_string()
        .contains("Private")
    );
    assert!(
        !call("relay_recall", json!({"project":"b"}))
            .to_string()
            .contains("hello")
    );
    assert!(
        call("relay_forget", json!({"project":"a","note_id":1}))
            .to_string()
            .contains("Deleted")
    );
}
