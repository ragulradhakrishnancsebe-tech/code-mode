from __future__ import annotations

import argparse
import os

from .server import build_server


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="code-mode",
        description="Serve the MCP servers in a config file through Code Mode.",
    )
    parser.add_argument(
        "--config",
        default=os.environ.get("CODE_MODE_CONFIG", "mcp.json"),
        help="config file (default: $CODE_MODE_CONFIG, then ./mcp.json)",
    )
    parser.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1", help="HTTP only")
    parser.add_argument("--port", type=int, default=8000, help="HTTP only")
    args = parser.parse_args()

    try:
        server = build_server(args.config)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    options = (
        {"host": args.host, "port": args.port} if args.transport == "http" else {}
    )
    try:
        server.run(transport=args.transport, show_banner=False, **options)
    except KeyboardInterrupt:
        pass
