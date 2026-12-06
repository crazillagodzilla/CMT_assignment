from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn

from .review_api import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Brasswork review app.")
    parser.add_argument("--input", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, default=Path("output"))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--frontend",
        type=Path,
        default=Path("frontend/dist"),
        help="Built React assets directory",
    )
    args = parser.parse_args()
    app = create_app(args.input, args.output, frontend_dir=args.frontend)
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
