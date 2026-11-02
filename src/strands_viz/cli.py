import argparse

LOOPBACK_HOSTS = ("127.0.0.1", "localhost")


def main(argv: list[str] | None = None) -> None:
    """Run the `strands-viz` command.

    Args:
        argv: The arguments after the program name. None reads them from the command line.

    Raises:
        SystemExit: The arguments are invalid, or the `serve` extra is not installed.
    """
    parser = argparse.ArgumentParser(prog="strands-viz", description="Visualize recorded Strands workflow runs.")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="Serve the runs as an HTTP API")
    serve.add_argument(
        "--dir",
        default=None,
        help="Project folder, or its .strands-viz folder (default: $STRANDS_VIZ_DIR, else ./.strands-viz)",
    )
    serve.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1, local only)")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--cors-origin", action="append", default=[], help="Allow this browser origin (repeatable)")
    args = parser.parse_args(argv)

    try:
        import fastapi  # noqa: F401
        import uvicorn
    except ImportError as exc:
        raise SystemExit(f'Missing dependency ({exc.name}). Install with: pip install "strands-viz[serve]"') from exc

    from .serve.app import create_app
    from .serve.repository.json_run_repository import JsonRunRepository

    if args.host not in LOOPBACK_HOSTS:
        print(
            f"WARNING: listening on {args.host}. Run files contain your prompts and model output, and this server "
            "has no authentication: anyone who can reach this port can read them. Only requests with the Host "
            "header localhost or 127.0.0.1 are accepted."
        )
    app = create_app(JsonRunRepository(args.dir), cors_origins=args.cors_origin)
    print(f"strands-viz serving http://{args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
