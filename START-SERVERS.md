# Start the MCP servers in Docker

This folder holds two servers:

| Folder | Container | Address | What it does |
| --- | --- | --- | --- |
| `excel-mcp-server-main` | `excel-mcp` | `http://127.0.0.1:8017/mcp` | Reads and writes Excel workbooks |
| `code-mode` | `code-mode` | `http://127.0.0.1:8000/mcp` | One server in front of Excel, Playwright (browser) and files |

Claude connects to `code-mode`, and `code-mode` connects to `excel-mcp`.
**Always start `excel-mcp` first.** If it is not ready, `code-mode` starts without the Excel tools.

Start Docker Desktop, then run all commands in **PowerShell**.

## First-time setup

### 1. Open this folder

```powershell
cd C:\Users\ragul\Music\mcp-servers
```

### 2. Build the images

```powershell
docker build -t excel-mcp-server .\excel-mcp-server-main
docker build -t code-mode .\code-mode
```

The first build downloads about 2 GB. Later builds are much faster.

### 3. Create and start the containers

Run the whole block in one PowerShell window, so both containers get the same token:

```powershell
# Create a random secret token
$env:EXCEL_MCP_AUTH_TOKEN = [guid]::NewGuid().ToString('N')

# Start Excel
docker run -d --name excel-mcp -p 127.0.0.1:8017:8017 -v "C:\Users\ragul\Documents\Excel:/data" -e EXCEL_MCP_AUTH_TOKEN excel-mcp-server

# Wait until Excel is ready
curl.exe -s -o NUL --max-time 5 --retry 30 --retry-delay 1 --retry-all-errors http://127.0.0.1:8017/mcp

# Start code-mode
docker run -d --init --name code-mode -p 127.0.0.1:8000:8000 -v "${PWD}\code-mode\workspace:/workspace" -e EXCEL_MCP_AUTH_TOKEN code-mode --transport http --host 0.0.0.0
```

You do not need to write the token down. The containers keep it.

### 4. Connect Claude Code

Run this once:

```powershell
claude mcp add --transport http --scope user code-mode http://127.0.0.1:8000/mcp
```

Then start a new Claude Code session.

## Every day

Start, for example after restarting the computer:

```powershell
docker start excel-mcp
curl.exe -s -o NUL --max-time 5 --retry 30 --retry-delay 1 --retry-all-errors http://127.0.0.1:8017/mcp
docker start code-mode
```

Stop:

```powershell
docker stop code-mode excel-mcp
```

## Check that it works

```powershell
docker ps
docker logs code-mode
claude mcp list
```

- `docker ps` shows `excel-mcp` and `code-mode` as `Up`.
- The `code-mode` log does **not** say `Skipping server 'excel'`.
- `claude mcp list` shows `code-mode` as connected.

Opening the addresses in a browser shows an error. That is normal: they only answer MCP clients.

## Your files

| Folder on your PC | Used for |
| --- | --- |
| `C:\Users\ragul\Documents\Excel` | Excel workbooks |
| `C:\Users\ragul\Music\mcp-servers\code-mode\workspace` | Files that code-mode and the browser save |

Removing the containers does not delete these files.

## Fix problems

| Problem | What to do |
| --- | --- |
| `The container name ... is already in use` | Use the commands in [Every day](#every-day), or start over as shown below |
| `Skipping server 'excel'` in the log | Run `docker restart code-mode` while `excel-mcp` is up |
| `No such container` or `Unable to find image` | They were removed. Do steps 1 to 3 again |
| `port is already allocated` | Another program or container uses port 8000 or 8017. Stop it first |
| Cannot connect to the Docker daemon | Start Docker Desktop and wait until it is running |

Start over, or apply a change to the code or `mcp.json`:

```powershell
docker rm -f code-mode excel-mcp
```

Then do steps 1 to 3 again.
