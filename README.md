![RelayVault](docs/relayvault.svg)

<p align="center"><b>English</b> · <a href="README.ru.md">Русский</a>　 /　 <a href="LICENSE">MIT</a>　 /　 Windows x64</p>

# One project memory for three coding agents

Start in Codex, switch to Antigravity, then open a fresh OpenCode chat. RelayVault brings recent decisions and relevant earlier answers into the new session automatically. Open the **same project folder** in each client.

**[Download the Windows installer ↓](https://github.com/Danon11/RelayVault/releases/download/v0.3.1/RelayVault-Setup.cmd)**　·　[Release notes](https://github.com/Danon11/RelayVault/releases/tag/v0.3.1)　·　[4M test data](probe-results.jsonl)

> **Privacy** · Installation enables automatic capture of prompts and final answers for your Windows user. The SQLite database is unencrypted. Connected clients can access all projects. With a Command Code key configured, eligible excerpts can leave your computer. Read [Data controls](#data-controls) before installing.

## A handoff in three chats

![Gemini named a rover. Two new sessions recovered the exact name.](docs/demo-en.svg)

This diagram condenses a real test. Gemini invented **Sirocco Alembic 6391**. Fresh Codex and OpenCode sessions reproduced it exactly. Neither question contained the answer or requested a memory lookup. In a separate control project, OpenCode answered **UNKNOWN** when asked for a label from the first project.

**Try it yourself.** Ask one client to invent a unique release name. Wait for the turn to finish, then open the same folder in another client and ask “What did we call the release?” Check the original and the summary in the dashboard.

## Install on Windows

1. Download [RelayVault-Setup.cmd](https://github.com/Danon11/RelayVault/releases/download/v0.3.1/RelayVault-Setup.cmd) and double-click it. The unsigned installer uses the current Windows account, downloads uv if needed, prepares Python 3.11, installs dependencies and verifies the multilingual MiniLM model. Internet access is required. If the model download fails, text search stays available. Run setup again to retry.
2. Restart your clients. In Codex, review the three RelayVault commands under **/hooks** and approve them if you trust them. In Antigravity, check **Customizations → Hooks**. OpenCode 2.6 loads the local plugin.
3. Open **RelayVault** from Start. Look for each client’s last event after its first turn. Windows starts the worker at sign-in.

The installer registers all three clients, writes backups beside modified configs and installs under `%LOCALAPPDATA%\Programs\RelayVault`. Existing registrations pointing elsewhere stop installation to avoid replacing a working setup. For an existing source checkout, update it in place. [Inspect the installer](packaging/setup.template) · [Build script](packaging/build.py)

## How recall works

| Stage | What happens |
|---|---|
| Capture | Hooks and the OpenCode plugin save up to 5,000 characters per side, scoped to the Git root or working folder. |
| Search | SQLite FTS5, local 384-dimensional MiniLM vectors and recency select up to six excerpts. |
| Restore | The next session receives original excerpts together with available summaries. Source file changes flag potentially stale notes. |
| Summarize | An optional background request to SubQ Savant 1.4 via Command Code condenses up to four eligible notes. A failed summary leaves the local text accessible. |

## A 4.1 million token retrieval test

One request per row. Three random markers were placed at the beginning, middle and end of repetitive synthetic text. The model returned them in order at every size.

| Input tokens reported by API | Time | In order |
|---:|---:|:---:|
| 8,333 | 8.9 s | 3/3 |
| 131,211 | 8.2 s | 3/3 |
| 1,048,716 | 25.7 s | 3/3 |
| **4,100,143** | **119.6 s** | **3/3** |

This measures marker retrieval through Command Code. It does not measure reasoning over a full codebase or enlarge the host agent’s context. Normal handoffs use short excerpts. [Raw results](probe-results.jsonl) · [Probe source](probe.py)

## Data controls

- Local search works without a key. To enable paid summaries, set `COMMANDCODE_API_KEY` for the worker or use PowerShell 7 and the DPAPI setup below. The default **$0.25/day UTC** estimate covers automatic summaries only. Manual calls and the probe are separate. A zero limit leaves jobs queued.
- Put `.relayvault-off` in the project root to skip automatic processing. Pause from the dashboard. Existing notes remain in `~/.relayvault/memory.sqlite3`. Secret filtering is imperfect. Recalled excerpts enter the receiving client’s model context.
- Git indexing covers tracked source files. Paths, hashes and symbol names stay in the local index. Text pasted into chat can appear in summaries. The MIT license covers RelayVault code. [MiniLM model](https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2) and third-party packages retain their own terms.

<details><summary>Optional cloud setup, developer checks and removal</summary>

Run in PowerShell 7, then restart the worker. Never paste a key into an issue.

~~~powershell
New-Item -ItemType Directory -Force ~/.relayvault | Out-Null
Read-Host -AsSecureString | ConvertFrom-SecureString | Set-Content ~/.relayvault/commandcode.dpapi -Encoding ascii
~~~

From a source checkout with Python 3.11 and Node.js for the plugin test:

~~~powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe test_bridge.py
.venv\Scripts\python.exe test_auto.py
.venv\Scripts\python.exe test_v3.py
~~~

To remove, close clients, stop the RelayVault worker, remove its Startup and Start menu shortcuts, the relayvault MCP registrations, RelayVault entries in Codex and Antigravity hooks.json, and the OpenCode plugins/relayvault directory. Remove the app folder only after checking the paths. The user database and key remain separate.

</details>

[MIT License](LICENSE) · [Report a bug](https://github.com/Danon11/RelayVault/issues)
