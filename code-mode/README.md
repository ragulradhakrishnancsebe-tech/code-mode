# code-mode

One MCP server in front of any number of others, using [FastMCP Code Mode](https://gofastmcp.com/docs/servers/transforms/code-mode).

The model sees three tools (`search`, `get_schema`, `execute`) instead of every
backend tool. It finds what it needs, then writes Python that chains the calls.
That code runs in FastMCP's Monty sandbox. The server itself runs in Docker, or
[directly on your computer](#run-without-docker). Playwright and filesystem are
configured in `mcp.json`; adding another server needs no code.

## How to use it

You need [Git](https://git-scm.com/) and [Docker](https://docs.docker.com/get-docker/),
with Docker running. The commands work in PowerShell, macOS and Linux shells.

**1. Get the code**

```shell
git clone https://github.com/ragulradhakrishnancsebe-tech/code-mode.git
cd code-mode/code-mode
```

**2. Build the image**

```shell
docker build -t code-mode .
```

Build again after changing `mcp.json`, `requirements.txt`, the `Dockerfile` or
anything in `src`.

**3. Start the server**

```shell
docker run -d --rm --init --name code-mode -p 127.0.0.1:8000:8000 -v "${PWD}/workspace:/workspace" code-mode --transport http --host 0.0.0.0
```

It listens on `http://127.0.0.1:8000/mcp`. There is no authentication, and all HTTP
clients share the same browser, so keep `127.0.0.1` in the `-p` option.

**4. Connect your MCP client**

For Claude Code, run this once, in the project where you want to use it:

```shell
claude mcp add --transport http code-mode http://127.0.0.1:8000/mcp
```

For other clients, add an HTTP server with the address from step 3.

**5. Ask for something**

Start a new session in your client and ask in plain words, for example:

> Use code-mode to open https://example.com and save the page text to example.md.

The file appears in the `workspace` folder. That is the only folder on your computer
that the tools can use.

**6. Stop the server**

```shell
docker stop code-mode
```

Repeat step 3 to start it again, also after restarting Docker or the computer.

### Try it without an MCP client

With [uv](https://docs.astral.sh/uv/) installed, the demo runs after step 2. It starts
its own container, opens a page with Playwright and saves it to `workspace/demo.md`:

```shell
uv run python examples/demo.py
```

## Let the MCP client start the server

With these settings, the client starts and stops its own container:

```json
{
  "mcpServers": {
    "code-mode": {
      "command": "docker",
      "args": [
        "run", "-i", "--rm", "--init",
        "-v", "C:/path/to/folder:/workspace",
        "code-mode"
      ]
    }
  }
}
```

`C:/path/to/folder` is the only folder on your computer that the tools can use.

## Run without Docker

If Windows has Smart App Control on, it blocks the Monty sandbox and `execute` fails
with "An Application Control policy has blocked this file". Turn it off, or
[use WSL](#wsl-with-smart-app-control-on).

You need [uv](https://docs.astral.sh/uv/), Google Chrome and Node.js 24 or later.
Install the two servers once, then try the demo:

```shell
npm install --global @playwright/mcp@0.0.88 @modelcontextprotocol/server-filesystem@2.6.0
uv run python examples/demo.py --local
```

For an MCP client:

```json
{
  "mcpServers": {
    "code-mode": {
      "command": "uv",
      "args": ["run", "--directory", "C:/path/to/code_mode", "python", "-m", "code_mode"],
      "env": { "CODE_MODE_WORKSPACE": "C:/path/to/folder" }
    }
  }
}
```

Without `CODE_MODE_WORKSPACE`, the tools use the `workspace` folder. No container
separates the servers from your computer here: only their own checks keep them in
that folder.

### WSL with Smart App Control on

Smart App Control does not check Linux programs. Install Ubuntu from PowerShell, and
restart the computer if Windows asks you to:

```powershell
wsl --install -d Ubuntu
```

In Ubuntu, go to this project with `cd /mnt/c/path/to/code_mode` and run this once:

```shell
curl -fsSL https://deb.nodesource.com/setup_24.x | sudo -E bash -
sudo apt install -y nodejs python3-venv
sudo npm install --global @playwright/mcp@0.0.88 @modelcontextprotocol/server-filesystem@2.6.0
sudo npx -y playwright install chrome
python3 -m venv ~/code-mode-env
~/code-mode-env/bin/pip install -r requirements.txt -e .
~/code-mode-env/bin/python examples/demo.py --local
```

The MCP client stays on Windows:

```json
{
  "mcpServers": {
    "code-mode": {
      "command": "wsl",
      "args": [
        "-d", "Ubuntu", "--cd", "C:/path/to/code_mode", "--",
        "env", "CODE_MODE_WORKSPACE=/mnt/c/path/to/folder",
        "~/code-mode-env/bin/code-mode"
      ]
    }
  }
}
```

When `requirements.txt` changes, run the `pip install` line again.

## Use it in another project

The same image works for every project: change the folder in `-v`. To give a project
its own set of servers, write an `mcp.json` for it and add this before `code-mode`:

```shell
-v C:/path/to/mcp.json:/app/mcp.json:ro
```

To use it as a Python library, run `uv add C:/path/to/code_mode`, then:

```python
from code_mode import build_server

build_server("mcp.json").run()
```

## Configuration

`mcpServers` is the usual MCP format, for local (`command`) and remote (`url`) servers:

```json
{
  "mcpServers": {
    "my-api": {
      "url": "https://example.com/mcp",
      "headers": { "Authorization": "Bearer ${MY_API_TOKEN}" }
    }
  }
}
```

- Tools are named `<server>_<tool>`, for example `playwright_browser_navigate`.
- `${VAR}` and `${VAR:-default}` read environment variables. Keep secrets there, and
  pass them to the container with `-e MY_API_TOKEN`.
- `"disabled": true` skips a server.
- `cwd` is the folder a local server runs in. Relative paths start from the folder
  that holds the config file.
- `timeout` limits each request to that server, in milliseconds.
- Over HTTP, `/health` answers 200 when every server responds, and otherwise 503 with
  the names of those that do not.
- A server that does not start is skipped with a warning on stderr. Restart to try
  it again.
- The `Dockerfile` installs the Playwright and filesystem servers and sets their
  versions; without Docker, the `npm install` command does. You can start any other
  npm server with `"command": "npx", "args": ["-y", "<package>"]`; in Docker it is
  downloaded at every start unless you add it to the `Dockerfile` too.

The optional `codeMode` section:

| Key | Default | Meaning |
| - | - | - |
| `excludeTools` | `[]` | Tools to remove completely, by full name |
| `maxToolCalls` | `50` | Tool calls allowed per `execute`; `null` for no limit |
| `timeoutSeconds` | `120` | Total time allowed per `execute`; `null` for no limit |

## Dependencies

The image installs from `requirements.txt`, which is generated from `uv.lock`. After
`uv add` or any other dependency change, update it and rebuild:

```shell
uv export --locked --no-dev --no-emit-project --no-hashes --no-annotate --output-file requirements.txt
docker build -t code-mode .
```

A test fails if you forget.

The `Dockerfile` pins its base images by digest, so a rebuild gives the same ones. Update
the digests from time to time to get security fixes.

## Security

The model's code has no access to files, the network or other programs. It can only
call the tools, so what matters is what they can do:

- **Filesystem** can read, change and delete anything in the folder you give it.
- **Playwright** can open any address your computer can reach, including your
  local network.
  `docker/start.sh` blocks private addresses with a firewall. It needs extra Docker
  options, so the `docker run` commands above do not use it; see the comments in it.
- **Tools that run code** bypass the sandbox. `mcp.json` excludes
  `playwright_browser_run_code_unsafe` for this reason. When you add or upgrade a
  server, look for similar tools and add them to `excludeTools`.
- **Chromium in Docker** runs without its own sandbox, which default containers do
  not support. A hostile page that breaks out of it could reach the mounted folder
  and the secrets passed to the container, but not the rest of your computer.

## Windows notes

**Smart App Control** can block unsigned programs with "An Application Control
policy has blocked this file":

- The Monty sandbox: run the server in Docker or WSL, where this does not apply, or
  turn the setting off for the whole PC in Windows Security > App & browser control.
- uv's own Python builds: `pyproject.toml` sets `python-preference = "system"` to
  use an installed python.org Python. Add the same setting to projects that use
  this one as a library.
- Generated launchers such as `code-mode.exe` and `pytest.exe`: use
  `python -m code_mode` and `python -m pytest`.

**OneDrive** marks synced folders read-only, so uv fails with "Access is denied"
when it updates `.venv`. It can also lock files in uv's shared cache, which breaks
installs in other projects with "os error 396"; `link-mode = "copy"` in
`pyproject.toml` prevents that. Best keep the project outside OneDrive. To repair a
`.venv` that is already affected:

```powershell
attrib -R .venv\* /S /D
uv sync
```

## Development

```shell
uv run python -m pytest
```

The tests of the image are skipped when Docker is not running or the image is not
built.
