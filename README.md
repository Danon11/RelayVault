![RelayVault](docs/relayvault.svg)

<p align="center"><b>English</b> · <a href="README.ru.md">Русский</a>　 /　 <a href="LICENSE">MIT</a>　 /　 Windows x64</p>

# One project memory for three coding agents

Start in Codex, switch to Antigravity, then open a fresh OpenCode chat. RelayVault brings recent decisions and relevant earlier answers into the new session automatically. Open the **same project folder** in each client.

**[Download the Windows installer ↓](https://github.com/Danon11/RelayVault/releases/download/v0.4.0/RelayVault-Setup.exe)**　·　[Release notes](https://github.com/Danon11/RelayVault/releases/tag/v0.4.0)　·　[4M test data](probe-results.jsonl)

> **Privacy** · Installation enables automatic capture of prompts and final answers for your Windows user. The SQLite database is unencrypted. Connected clients can access all projects. With a Command Code key configured, eligible excerpts can leave your computer. Read [Data controls](#data-controls) before installing.

## Which model should I use for 4M tokens?

We recommend **[SubQ Savant 1.4](https://commandcode.ai/models/subq-savant-1-4)** for large collections of project evidence. RelayVault calls `subquadratic/subq-savant-1.4` through Command Code. [SubQ's model guide](https://docs.subq.ai/using-the-api/models/) lists a **4,194,304-token** context window. Leave room for instructions, the question and the response. Each coding agent keeps its own context limit.

| Task | Suggested workflow |
|---|---|
| Switch coding agents | Open the same folder and ask “Which test was failing when we stopped?” Local SQLite and MiniLM usually suffice. |
| Reconstruct an incident | Select sanitized logs and decisions. Ask Savant to build a timeline, separate observations from hypotheses and cite note IDs. |
| Review a migration | Save approved excerpts of requirements, code and tests. Ask “Which requirements did the port miss? Cite the evidence by ID.” |
| Compare document revisions | Ask for conflicting rules, the earlier and later wording, and the supporting note IDs. |

For a large review, save approved excerpts with `relay_save` and `share=true`, look up IDs with `relay_recall`, then pass the selection to `relay_savant`. Example arguments for existing notes:

~~~json
{"project":"atlas","note_ids":[12,18,24],"question":"Build a timeline. Cite a note ID for each finding."}
~~~

Limits are 100,000 characters per manual note, 4,000 IDs per request and roughly 15 MB of text before serialization. Token counts depend on the material. The indexer keeps source files local. Routine summaries use up to four eligible notes.

## Rust performance

On one Windows PC, median `SessionStart` latency fell from **167.5 ms to 25.1 ms** (about **6.7× faster**). Each implementation ran in a fresh process against the same SQLite database of 1,000 synthetic Russian notes, with two warm-ups and 20 timed runs each. This measures startup and retrieval. Cloud inference time was excluded.

Rust powers the MCP server, hooks, search, worker, dashboard server and installer. OpenCode uses a small JavaScript adapter and the browser renders HTML and JavaScript. No Python runtime is required.

## A handoff in three chats

![Gemini named a rover. Two new sessions recovered the exact name.](docs/demo-en.svg)

**Version 0.3 demo.** This diagram condenses a real test. Gemini invented **Sirocco Alembic 6391**. Fresh Codex and OpenCode sessions reproduced it exactly. Neither question contained the answer or requested a memory lookup. In a separate control project, OpenCode answered **UNKNOWN** when asked for a label from the first project.

**Try it yourself.** Ask one client to invent a unique release name. Wait for the turn to finish, then open the same folder in another client and ask “What did we call the release?” Check the original and the summary in the dashboard.

## Install on Windows

1. Download [RelayVault-Setup.exe](https://github.com/Danon11/RelayVault/releases/download/v0.4.0/RelayVault-Setup.exe) and double-click it. The unsigned Windows x64 installer bundles ONNX Runtime and downloads MiniLM with checksum verification. If the download fails, text search stays available.
2. Restart your clients. In Codex, review the three RelayVault commands under **/hooks** and approve them if you trust them. In Antigravity, check **Customizations → Hooks**. OpenCode 2.6 loads the local plugin.
3. Open **RelayVault** from Start. Look for each client’s last event after its first turn. Windows starts the worker at sign-in.

Setup replaces RelayVault registrations in all three clients, writes backups alongside changed configs and reuses the 0.3 database. [Installer source](src/install.rs) · `%LOCALAPPDATA%\Programs\RelayVault\0.4.0`

## How recall works

| Stage | What happens |
|---|---|
| Capture | Hooks and the OpenCode plugin save up to 5,000 characters per side, scoped to the Git root or working folder. |
| Search | SQLite FTS5, local 384-dimensional MiniLM vectors and recency select up to six excerpts. |
| Restore | The next session receives original excerpts together with available summaries. Source file changes flag potentially stale notes. |
| Summarize | An optional background request to SubQ Savant 1.4 via Command Code condenses up to four eligible notes. A failed summary leaves the local text accessible. |

## A 4.1 million token retrieval test

**Version 0.3 measurements.** One request per row. Three random markers were placed at the beginning, middle and end of repetitive synthetic text. The model returned them in order at every size.

| Input tokens reported by API | Time | In order |
|---:|---:|:---:|
| 8,333 | 8.9 s | 3/3 |
| 131,211 | 8.2 s | 3/3 |
| 1,048,716 | 25.7 s | 3/3 |
| **4,100,143** | **119.6 s** | **3/3** |

This measures marker retrieval through Command Code. It does not measure reasoning over a full codebase or enlarge the host agent’s context. Normal handoffs use short excerpts. [Raw results](probe-results.jsonl) · [Probe source](src/worker.rs)

A separate Rust 0.4 run retrieved all three markers in order at 8,281 input tokens in 4.29 s. Running `relayvault.exe probe 4100000` makes four billable requests of increasing size.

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

Build on Windows x64 with stable Rust (edition 2024) and MSVC build tools. For the self-contained installer, point `ORT_ROOT` at the unpacked onnxruntime 1.32.0 Windows x64 wheel's `onnxruntime` folder containing `capi/onnxruntime.dll`, `LICENSE` and `ThirdPartyNotices.txt`.

~~~powershell
cargo test --release --locked
cargo build --release --locked
$env:ORT_ROOT = 'C:\build\onnxruntime'
.\packaging\build.ps1
~~~

Set `RELAY_SUBQ=0` for the worker and clients to disable cloud requests. Automatic capture marks eligible text as shareable. Review earlier notes before adding credentials. Manual saves default to private.

To remove, close clients, stop the RelayVault worker, remove its Startup and Start menu shortcuts, the relayvault MCP registrations, RelayVault entries in Codex and Antigravity hooks.json, and the OpenCode plugins/relayvault directory. Remove the app folder only after checking the paths. The user database and key remain separate.

</details>

[MIT License](LICENSE) · [Report a bug](https://github.com/Danon11/RelayVault/issues)
