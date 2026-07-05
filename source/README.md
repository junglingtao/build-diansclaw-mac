# DiansClaw

DiansClaw is a lightweight personal AI agent framework. Built on a ReAct agent
core, it layers on a Web UI (DiansClaw), multiple IM channels, a Skills / MCP
tool system, scheduled tasks, and Heartbeat. For Windows, it provides an
offline packaging pipeline based on **AutoCython + PyInstaller** — the resulting
artifact bundles a portable Chrome and a self-contained Python runtime, so users
can just double-click to launch.

---

## Table of Contents

- [Architecture](#architecture)
- [Shared Prerequisites](#shared-prerequisites-both-paths-need-these)
- [Installation](#installation)
  - [Option A: Local Python dev environment](#option-a-local-python-dev-environment)
  - [Option B: Windows packaged distribution (AutoCython + PyInstaller)](#option-b-windows-packaged-distribution-autocython--pyinstaller)
- [Running](#running)
- [Configuration](#configuration)

---

## Architecture

DiansClaw is an event-driven Agent Gateway: `AgentLoopDispatcher` subscribes to
messages from multiple IM / Web channels, spawns an independent `AgentLoop` per
conversation, produces tool calls and responses through an LLM Provider, and
then `ChannelManager` streams results back to the originating channel.

### Core modules (`DiansClaw/`)

| Directory       | Purpose                                                                                                                     |
| --------------- | --------------------------------------------------------------------------------------------------------------------------- |
| `agent/`        | ReAct main loop (`AgentLoop`), `AgentLoopDispatcher` (per-session dispatch with concurrency), subagents, memory, skill assembly & context composition |
| `agent/tools/`  | Built-in tools: `shell`, `filesystem`, `web` (Playwright), `message`, `spawn` (sub-agents), `cron`, `mcp`, `report`         |
| `providers/`    | LLM integration layer (OpenAI-compatible), unified `StreamDelta` streaming protocol with delta buffering and transcription  |
| `bus/`          | In-process message bus connecting channels ↔ agents (inbound / outbound events)                                             |
| `channels/`     | IM / Web adapters: `diansclaw` (Web UI), `telegram`, `qq`                                                                   |
| `skills/`       | Built-in skill packages (see below); loaded on demand by the Agent via the `Skill` tool                                     |
| `session/`      | Session and conversation history persistence (keyed by `channel:chat_id`)                                                   |
| `cron/`         | Scheduled task service; triggers full Agent flows via `AgentLoopDispatcher.process_direct`                                  |
| `heartbeat/`    | Periodic heartbeat for background autonomous tasks and passive reminders                                                    |
| `manager/`      | Runtime context, config, and skill management API (consumed by the DiansClaw frontend)                                       |
| `config/`       | Config schema, loading, defaults, and interactive init (stored in `~/.diansclaw/*.json`)                                     |
| `startup/`      | Startup tasks: banner, logging, Chrome detection, exec-tool venv setup, optional skill sync                                 |
| `templates/`    | Workspace templates (`en` / `cn`); synced to the user workspace on first launch                                             |
| `security/`     | Tool-call permission checks and allow-lists                                                                                 |

### Built-in Skills

| Type                       | Skills                                                                                                                    | Notes                                                  |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------ |
| Internal (`skills/internal`) | `memory`, `cron`, `github`, `tmux`, `skill-creator`                                                                       | Available automatically at startup                     |
| Optional (`skills/optional`) | `weather`, `news-reader`, `internet-trending`, `read-office-files`, `create-docx`, `create-pptx`                          | Synced to workspace on first launch; toggle in the UI  |

The optional `create-docx` and `create-pptx` skills call DiansClaw's bundled Python
runtime through the `exec` tool (see [Shared Prerequisites](#shared-prerequisites-both-paths-need-these)),
so Office files can be generated even on machines without a system Python.

### Lightsear (`lightsear/`)

`lightsear/` is DiansClaw's lightweight web search and scraping library (built on
Playwright + real Chrome via CDP). It wraps Google, Bing, DuckDuckGo, and Baidu
under a unified API and powers the `web` tool as well as skills like
`news-reader` and `internet-trending`. Chrome path, proxy, and other settings
are controlled through `tools.web`. See `docs/Lightsear.md` for details.

### Frontend (`DiansClawWeb/`)

`DiansClawWeb/diansclaw_frontend/` contains the Vite + TypeScript Web UI source.
`npm run build` produces the `dist/` static assets, which are served directly
by the DiansClaw web UI channel at runtime.

### Windows packaging resources (`resources/` + `build/`)

| Path                             | Purpose                                                                                                                              |
| -------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| `resources/packpy/win64/`        | Offline Python environment: `python-build-standalone/` + offline wheels. On first launch, `startup/python_env.py` creates a venv under `.venvs/dev/` for the `exec` tool. |
| `resources/chrome/chrome-win64/` | Portable Chrome for Playwright / Web tool / Lightsear in offline scenarios                                                           |
| `build/install.py`               | Build script: compiles `diansclaw` / `lightsear` to `.pyd` via AutoCython, then bundles the executable, frontend `dist/`, packpy, and Chrome into a one-folder PyInstaller app |
| `build/main.py`                  | The PyInstaller entry point that actually runs after packaging (includes dependency anchors and crash logging)                       |

---

## Shared Prerequisites (both paths need these)

Whether you're doing **local Python development** or **Windows packaging**, the
DiansClaw runtime depends on two external resources that are not committed to the
repository. You need to place them under `resources/` manually (both are already
in `.gitignore`):

### 1. Portable Chrome — `resources/chrome/chrome-win64/`

Used by the `web` tool, Lightsear, and Playwright via CDP. We recommend Google's
**Chrome for Testing** (best version compatibility with Playwright).

- Download: <https://googlechromelabs.github.io/chrome-for-testing/>
  (choose `chrome` → `win64`, download the zip for your platform)
- Extract and place the entire `chrome-win64/` directory under `resources/chrome/`:

  ```text
  resources/chrome/chrome-win64/chrome.exe   <-- must exist
  ```

- The path is controlled by `tools.web.chrome_executable_path` in
  `~/.diansclaw/tools.json`, which defaults to
  `./resources/chrome/chrome-win64/chrome.exe` — so it works out of the box.
- If you prefer using a system-installed Chrome / Chromium, set
  `chrome_executable_path` to an absolute path; in that case you can skip this step.

### 2. Standalone Python runtime — `resources/packpy/win64/python-build-standalone/`

Powers the `exec` tool (and skills like `create-docx` / `create-pptx`).
DiansClaw uses it to create an isolated venv under
`resources/packpy/win64/.venvs/dev/`, decoupled from the host Python so user
scripts can install packages freely without polluting the main environment.

- Repository: <https://github.com/astral-sh/python-build-standalone>
- Downloads: <https://github.com/astral-sh/python-build-standalone/releases>
  (for Windows, pick `cpython-3.x.x+yyyymmdd-x86_64-pc-windows-msvc-install_only.tar.gz`)
- Extract and place the entire directory at:

  ```text
  resources/packpy/win64/python-build-standalone/   <-- should contain python.exe
  ```

- Then run the prep script to download offline wheels needed by the `exec` tool:

  ```powershell
  cd resources\packpy\win64
  .\build.ps1
  ```

  This invokes the standalone Python's `pip download` to fetch the packages
  listed in `requirements.txt` (e.g. `python-docx`, `python-pptx`) into
  `resources/packpy/win64/wheels/`.

> Both resources are required for local dev and packaging:
>
> - In dev mode, DiansClaw reads them directly from `resources/` on first use.
> - In packaging mode, `build/install.py` copies the entire `resources/` tree
>   into the PyInstaller artifact.
>
> If you never plan to use the `web` tool, you can skip Chrome. If you never
> plan to use the `exec` tool (or skills that depend on it), you can skip
> python-build-standalone. Otherwise, prepare both.

---

## Installation

DiansClaw offers two paths: for development or self-hosted environments, go with
**local Python**; for non-developer users or offline deployments, use the
**Windows packaged distribution**.

### Option A: Local Python dev environment

Best for development, debugging, or running within an existing Python setup.

**Prerequisites**

- Python ≥ 3.11
- Node.js ≥ 18 (to build the frontend)
- A virtual environment is recommended (`conda` or `venv`)
- You've completed the [Shared Prerequisites](#shared-prerequisites-both-paths-need-these):
  `resources/chrome/chrome-win64/` and `resources/packpy/win64/python-build-standalone/`

**Setup**

```bash
# 1. Clone the repo
git clone https://github.com/<your-org>/DiansClaw.git
cd DiansClaw

# 2. Place chrome-win64/ and python-build-standalone/ under resources/
#    (see Shared Prerequisites above)

# 3. Create and activate a virtual environment
python -m venv .venv
# Windows
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

# 4. Install DiansClaw in editable mode
pip install -e .

# 5. Build the DiansClaw frontend
cd DiansClawWeb/diansclaw_frontend
npm install
npm run build
cd ../..
```

**Launch**

```bash
python -m DiansClaw                         # Launch DiansClaw
python -m DiansClaw --workspace ~/.diansclaw/workspace --verbose
```

On first launch, DiansClaw will prompt for your OpenAI Base URL, API Key, default
model, and template language. Results are saved to
`~/.diansclaw/{config,providers,channels,tools}.json` (four sidecar files split
by concern).

### Option B: Windows packaged distribution (AutoCython + PyInstaller)

Ideal for: target machines with no Python, no network, and users who don't want
to think about environments. The final artifact is a `build/win/dist/DiansClaw/`
one-folder directory (containing `DiansClaw.exe` and all runtime resources). Zip
it up, copy it over, unzip and run.

#### A. Build machine: creating the package

1. **Prepare portable Chrome and standalone Python**

   Follow the [Shared Prerequisites](#shared-prerequisites-both-paths-need-these) to:

   - Extract Chrome for Testing into `resources/chrome/chrome-win64/`
   - Extract python-build-standalone into
     `resources/packpy/win64/python-build-standalone/` and run `.\build.ps1` once
     to populate `resources/packpy/win64/wheels/` with offline wheels
     (`python-docx`, `python-pptx`, etc.)

   `build/install.py` copies the entire `resources/` directory into the
   PyInstaller output — this is what makes the package self-contained on the
   target machine.

2. **Install the packaging toolchain**

   In your packaging Python environment:

   ```powershell
   pip install pyinstaller
   pip install AutoCython-jianjun   # provides the AutoCython command
   ```

3. **One-command build**

   ```powershell
   python build\install.py
   ```

   Common flags (combinable):

   | Flag                       | Description                                                                                |
   | -------------------------- | ------------------------------------------------------------------------------------------ |
   | `--clean`                  | Wipe `build/win/` intermediates before building                                            |
   | `--skip-frontend-build`    | Skip `npm install` + `npm run build`; reuse existing `diansclaw_frontend/dist/`             |
   | `--skip-npm-install`       | Run `npm run build` only, without re-fetching dependencies                                 |
   | `--skip-cython`            | Skip AutoCython compilation; reuse the previous `build/win/cython-src/`                    |
   | `--keep-source`            | Keep `.py` source files after AutoCython (default: replace with `.pyd`)                    |
   | `--strict-resources`       | Fail fast if packpy / chrome / frontend resources are missing (default: warn)              |
   | `--windowed`               | Build GUI version (no console); default is `--console` for startup log visibility          |
   | `--autocython-workers N`   | Concurrency passed through to AutoCython                                                   |

   Build pipeline:

   1. `npm run build` generates the frontend `dist/`
   2. AutoCython compiles `DiansClaw/` and `lightsear/` packages to `.pyd` (written to `build/win/cython-src/`); files like `__init__.py`, `__main__.py`, and schemas with special markers are kept as `.py`
   3. `resources/` is copied to `build/win/resources/` (used as PyInstaller `--add-data` source)
   4. PyInstaller builds a one-folder app from `build/main.py`, auto-collecting all third-party deps (aiohttp, httpx, openai, telegram, botpy, playwright, lxml, …)
   5. Frontend `dist/`, `templates/`, `skills/`, and `resources/` are bundled in

   Final artifact: `build/win/dist/DiansClaw/DiansClaw.exe` (runtime dependencies alongside it).

#### B. Target machine: running

Copy the entire `build/win/dist/DiansClaw/` directory to the target machine.

```powershell
cd <DiansClaw directory>
.\DiansClaw.exe
```

On first launch:

- `startup/python_env.py` creates an exec-tool venv under
  `resources\packpy\win64\.venvs\dev\` using `python-build-standalone` and
  installs dependencies offline from `wheels\`
- The launcher prompts for OpenAI Base URL, API Key, default model, and
  template language; results are written to `~/.diansclaw/` and reused on
  subsequent launches
- Once ready, the DiansClaw frontend opens automatically

Crash information is written to `DiansClaw-crash.log` in the same directory as
`DiansClaw.exe`.

> To reset your configuration entirely: delete `~/.diansclaw/` and relaunch to
> re-run the wizard. Or, with the exec venv active:
>
> ```powershell
> python -c "from DiansClaw.config.loader import prompt_configs; prompt_configs()"
> ```

---

## Running

```bash
python -m DiansClaw                          # Launch with defaults
python -m DiansClaw --workspace D:\diansclaw\ws   # Custom workspace
python -m DiansClaw --config path\to\config.json   # Custom config directory (with sidecars)
python -m DiansClaw --verbose                # Verbose logging
```

After launch:

- **DiansClaw Web UI**: defaults to `http://127.0.0.1:8899/`; change `diansclaw.host` / `diansclaw.port` in `~/.diansclaw/channels.json`
- **Telegram / QQ**: fill in Bot Token / AppID + Secret in `channels.json` and set `enabled` to `true`
- **Heartbeat**: runs background tasks every 30 minutes by default (disable or adjust interval in `config.json` under `gateway.heartbeat`)
- **Cron**: registered jobs are persisted in `cron/jobs.json`; each trigger runs a full Agent flow with context

---

## Configuration

DiansClaw uses a four-file config layout — one `config.json` plus three sidecar
files — stored under `~/.diansclaw/`, with each file handling one concern:

| File             | Contents                                                                                      |
| ---------------- | --------------------------------------------------------------------------------------------- |
| `config.json`    | `agents.defaults` (model, temperature, memory window, etc.) + `gateway` (heartbeat)           |
| `providers.json` | `openai.api_key` / `api_base` / `extra_headers` / `recommended_models`                        |
| `channels.json`  | Toggles and credentials for `telegram`, `qq`, and `diansclaw` channels                         |
| `tools.json`     | `tools.web` (Playwright / portable Chrome / Lightsear search engine toggles), `tools.exec`, MCP servers, `restrictToWorkspace` |

Additional notes:

- The workspace defaults to `~/.diansclaw/workspace/`. On first launch, templates
  are synced from `diansclaw/templates/` based on `agents.defaults.templateLocale`
  (`en` / `cn`).
- Scheduled tasks are stored at `~/.diansclaw/cron/jobs.json` and loaded by `CronService`.
- Logs go to `~/.diansclaw/logs/`; media files are written per-channel under `~/.diansclaw/media/`.
- The Gateway can start without an API Key; you can fill it in later from the
  DiansClaw Config panel. Only one warning is emitted before the first request.
- Missing sidecar files are automatically backfilled with in-memory values (or
  schema defaults) on save.

---

## License

MIT
