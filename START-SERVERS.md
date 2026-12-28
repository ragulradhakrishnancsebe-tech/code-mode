# Start the MCP servers in Docker

This folder holds two servers:

| Folder | Container | Address | What it does |
| --- | --- | --- | --- |
| `excel-mcp-server-main` | `excel-mcp` | `http://127.0.0.1:8017/mcp` | Reads and writes Excel workbooks |
| `code-mode` | `code-mode` | `http://127.0.0.1:8000/mcp` | One server in front of Excel, Playwright (browser) and files |

Claude connects to `code-mode`, and `code-mode` connects to `excel-mcp`.
[compose.yaml](compose.yaml) starts both in the right order.

Start Docker Desktop, then run all commands in **PowerShell**.

## First-time setup

### 1. Open this folder

```powershell
cd C:\Users\ragul\Music\mcp-servers
```

### 2. Create the settings file

Skip this if `.env` already exists. Copy the example, then fill in the token and the Excel folder:

```powershell
Copy-Item .env.example .env
notepad .env
```

`.env` holds a secret. Git ignores it; do not share it.

### 3. Build and start

If you have containers from before `compose.yaml` existed, remove them first. Your files stay:

```powershell
docker rm -f code-mode excel-mcp
```

Then:

```powershell
docker compose up -d --build --wait
```

The first build downloads about 2 GB. Later builds are much faster.

### 4. Connect Claude Code

Run this once:

```powershell
claude mcp add --transport http --scope user code-mode http://127.0.0.1:8000/mcp
```

Then start a new Claude Code session.

## Every day

The servers start again by themselves after a crash, and whenever Docker Desktop starts.
To start Docker Desktop with Windows, turn on **Settings > General > Start Docker Desktop
when you sign in**.

```powershell
docker compose stop      # Stop. They stay stopped until you start them.
docker compose up -d     # Start
```

## Check that it works

```powershell
docker compose ps
claude mcp list
```

- `docker compose ps` shows both servers as `healthy`.
- `claude mcp list` shows `code-mode` as connected.

`code-mode` is `unhealthy` when it, or a server behind it, does not answer. Docker does not
restart it for that: run `docker compose restart code-mode`.

Opening the addresses in a browser shows an error. That is normal: they only answer MCP clients.

## Your files

| Folder on your PC | Used for |
| --- | --- |
| `C:\Users\ragul\Documents\Excel` | Excel workbooks |
| `C:\Users\ragul\Music\mcp-servers\code-mode\workspace` | Files that code-mode and the browser save |

Removing the containers does not delete these files.

Browser logs (`console-<time>.log`) and page snapshots (`page-<time>.yml`) in `workspace` are
deleted after 24 hours. Other files are kept. Change the time with `WORKSPACE_KEEP_HOURS` in `.env`.

## Limits

- **Private addresses are blocked.** The browser can open public websites, but not `localhost`,
  your home or company network, or cloud metadata addresses. The one exception is `excel-mcp`,
  which asks for its token.
- **Memory, processor and process limits** are set in `compose.yaml`. If a container restarts
  while you use heavy pages, raise its `mem_limit` and `memswap_limit`.
- **There is no login.** Keep `127.0.0.1` in the `ports` lines.

## Fix problems

| Problem | What to do |
| --- | --- |
| `The container name ... is already in use` | Run `docker rm -f code-mode excel-mcp`, then `docker compose up -d` |
| `code-mode` is `unhealthy` | Run `docker compose logs code-mode`, then `docker compose restart code-mode` |
| `Set it in .env` | Do step 2 again |
| `port is already allocated` | Another program or container uses port 8000 or 8017. Stop it first |
| Cannot connect to the Docker daemon | Start Docker Desktop and wait until it is running |

Apply a change to the code, `mcp.json`, `compose.yaml` or `.env`:

```powershell
docker compose up -d --build --wait
```
