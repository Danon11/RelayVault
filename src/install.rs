use super::*;
use toml_edit::{Array, DocumentMut, Table, value};
fn read(p: &Path) -> Result<String> {
    if !p.exists() {
        return Ok(String::new());
    }
    Ok(fs::read_to_string(p)?
        .trim_start_matches('\u{feff}')
        .to_owned())
}
fn write(p: &Path, s: &str) -> Result<()> {
    fs::create_dir_all(p.parent().unwrap())?;
    if p.exists() {
        if read(p)? == s {
            return Ok(());
        }
        fs::copy(
            p,
            p.with_extension(format!(
                "relay-{}.bak",
                SystemTime::now().duration_since(UNIX_EPOCH)?.as_nanos()
            )),
        )?;
    }
    let tmp = p.with_extension("rv.tmp");
    fs::write(&tmp, s)?;
    fs::rename(tmp, p)?;
    Ok(())
}
fn config(p: &Path) -> Result<V> {
    if p.exists() {
        Ok(serde_json::from_str(&read(p)?)?)
    } else {
        Ok(json!({}))
    }
}
pub fn register(exe: &Path, root: &Path, codex: &Path) -> Result<()> {
    let bin = exe.to_string_lossy().replace(r"\", "/");
    let path = codex.join("config.toml");
    let mut doc = read(&path)?.parse::<DocumentMut>()?;
    let mut entry = Table::new();
    entry["command"] = value(&bin);
    entry["args"] = value(["mcp", "codex"].into_iter().collect::<Array>());
    entry["env_vars"] = value(
        ["COMMANDCODE_API_KEY", "RELAY_SUBQ"]
            .into_iter()
            .collect::<Array>(),
    );
    entry["tool_timeout_sec"] = value(600);
    if !doc.contains_key("mcp_servers") {
        doc["mcp_servers"] = toml_edit::Item::Table(Table::new())
    }
    doc["mcp_servers"]["relayvault"] = toml_edit::Item::Table(entry);
    let mut changes = vec![(path, doc.to_string())];
    for (c, folder) in [
        ("codex", codex.to_owned()),
        ("antigravity", root.join(".gemini/config")),
        ("opencode", root.join(".config/opencode")),
    ] {
        if c != "codex" {
            let p = folder.join(if c == "opencode" {
                "opencode.json"
            } else {
                "mcp_config.json"
            });
            let mut v = config(&p)?;
            if c == "opencode" {
                let nested = v["mcp"]["servers"].is_object();
                let mut item =
                    json!({"type":"local","command":[bin,"mcp",c],"enabled":true,"timeout":600000});
                if nested {
                    item["timeout"] = json!({"execution":600000});
                    item["protocol"] = json!("legacy");
                    item["codemode"] = json!(false);
                    v["mcp"]["servers"]["relayvault"] = item
                } else {
                    v["mcp"]["relayvault"] = item
                }
                let dir = folder.join("plugins/relayvault");
                changes.push((
                    dir.join("index.mjs"),
                    include_str!("../opencode.mjs").into(),
                ));
                changes.push((dir.join("runtime.json"), json!([bin, "hook"]).to_string()));
            } else {
                v["mcpServers"]["relayvault"] = json!({"command":bin,"args":["mcp",c]})
            }
            changes.push((p, serde_json::to_string_pretty(&v)?));
        }
        if c == "opencode" {
            continue;
        }
        let p = folder.join("hooks.json");
        let mut v = config(&p)?;
        let cmd = if bin.contains(' ') {
            format!("\"{bin}\" hook {c}")
        } else {
            format!("{bin} hook {c}")
        };
        let handler = json!({"type":"command","command":cmd});
        for ev in ["SessionStart", "Stop", "UserPromptSubmit"] {
            if c == "codex" {
                let arr = &mut v["hooks"][ev];
                if arr.is_null() {
                    *arr = json!([])
                }
                let list = arr.as_array_mut().context("Malformed hooks")?;
                list.retain(|el| {
                    let old = val(&el["hooks"][0]["command"]).to_lowercase();
                    !(el["hooks"].as_array().is_some_and(|x| x.len() == 1)
                        && (old.ends_with("relayvault.exe hook codex")
                            || old.ends_with("relayvault.exe\" hook codex")
                            || (old.contains("relayvault/")
                                && old.contains("lifecycle.py")
                                && old.ends_with(" codex"))))
                });
                list.push(json!({"hooks":[handler]}));
            } else if ev != "UserPromptSubmit" {
                v["relayvault"][ev] = json!([handler]);
            }
        }
        changes.push((p, serde_json::to_string_pretty(&v)?));
    }
    for (p, s) in changes {
        write(&p, &s)?
    }
    Ok(())
}
fn download() -> Result<()> {
    let dir = home().join(".relayvault/encoder");
    fs::create_dir_all(&dir)?;
    for (file, dest, hash) in [
        (
            "tokenizer.json",
            "tokenizer.json",
            "b60b6b43406a48bf3638526314f3d232d97058bc93472ff2de930d43686fa441",
        ),
        (
            "onnx/model_quantized.onnx",
            "verified.onnx",
            "66fc00f5f29afcaff34092e1bdd20008ca3918265a82fb9695a551e510cc4ebc",
        ),
    ] {
        let target = dir.join(dest);
        if target.exists() && format!("{:x}", Sha256::digest(fs::read(&target)?)) == hash {
            continue;
        }
        let url = format!(
            "https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/resolve/main/{file}"
        );
        let temp = target.with_extension("partial");
        ensure!(
            Command::new("curl.exe")
                .args(["-fsSL", "--retry", "1", "--max-time", "180", &url, "-o"])
                .arg(&temp)
                .status()?
                .success(),
            "Model download failed"
        );
        ensure!(
            format!("{:x}", Sha256::digest(fs::read(&temp)?)) == hash,
            "Model checksum mismatch"
        );
        fs::rename(temp, target)?;
    }
    Ok(())
}
pub fn install(d: &Db, smoke: bool) -> Result<()> {
    let root = home();
    let dir = PathBuf::from(env::var_os("LOCALAPPDATA").context("LOCALAPPDATA")?)
        .join("Programs/RelayVault/0.4.0");
    fs::create_dir_all(&dir)?;
    let exe = dir.join("relayvault.exe");
    let src = env::current_exe()?;
    if src != exe && (!exe.exists() || fs::read(&src)? != fs::read(&exe)?) {
        fs::copy(src, &exe)?;
    }
    #[cfg(feature = "bundle")]
    {
        let dll = dir.join("onnxruntime.dll");
        let bytes = include_bytes!(env!("RV_ORT"));
        if !dll.exists() || fs::read(&dll)?.as_slice() != bytes.as_slice() {
            fs::write(dll, bytes)?;
        }
        fs::write(dir.join("ORT-LICENSE"), include_bytes!(env!("RV_LICENSE")))?;
        fs::write(
            dir.join("ORT-NOTICES.txt"),
            include_bytes!(env!("RV_NOTICES")),
        )?;
    }
    fs::write(dir.join("LICENSE"), include_str!("../LICENSE"))?;
    if !smoke && let Err(e) = download() {
        eprintln!("{e}. FTS5 remains available.")
    }
    register(
        &exe,
        &root,
        &env::var_os("CODEX_HOME")
            .map(PathBuf::from)
            .unwrap_or(root.join(".codex")),
    )?;
    if smoke {
        return Ok(());
    }
    let script = r#"$ErrorActionPreference='Stop';$ws=New-Object -ComObject WScript.Shell;foreach($s in @('Startup|RelayVault Worker|worker','Programs|RelayVault|dashboard')){$a=$s.Split('|');$l=$ws.CreateShortcut((Join-Path ([Environment]::GetFolderPath($a[0])) ($a[1]+'.lnk')));$l.TargetPath=$env:RV_EXE;$l.WorkingDirectory=Split-Path $env:RV_EXE;$l.Arguments=$a[2];$l.WindowStyle=7;$l.Save()}"#;
    ensure!(
        Command::new("powershell.exe")
            .env("RV_EXE", &exe)
            .args(["-NoProfile", "-NonInteractive", "-Command", script])
            .status()?
            .success(),
        "Shortcut creation failed"
    );
    let lock = fs::OpenOptions::new()
        .create(true)
        .truncate(false)
        .write(true)
        .open(path().with_extension("lock"))?;
    if lock.try_lock().is_err() {
        put(d, "stop", 1)?;
        let mut ready = false;
        for _ in 0..100 {
            sleep(Duration::from_millis(100));
            if lock.try_lock().is_ok() {
                ready = true;
                break;
            }
        }
        put(d, "stop", 0)?;
        ensure!(ready, "Existing worker still active")
    }
    put(d, "stop", 0)?;
    drop(lock);
    use std::os::windows::process::CommandExt;
    for mode in ["worker", "dashboard"] {
        Command::new(&exe)
            .arg(mode)
            .creation_flags(0x08000000)
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()?;
    }
    println!("Restart clients. Review RelayVault commands under /hooks in Codex.");
    Ok(())
}
