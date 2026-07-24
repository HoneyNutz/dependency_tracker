"""Dependency Tracker — entry point.

Usage:
    uv run python -m dependency_tracker [--host HOST] [--port PORT] [--debug]
"""

import argparse
import sys


def main():
    parser = argparse.ArgumentParser(
        description="Dependency Tracker — visualize and analyze Python package dependencies"
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind to (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5000, help="Port to bind to (default: 5000)")
    parser.add_argument("--debug", action="store_true", help="Enable Flask debug mode")
    args = parser.parse_args()

    from dependency_tracker.web.app import create_app

    app = create_app()
    print(f"\n  🔍 Dependency Tracker running at http://{args.host}:{args.port}\n")
    app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == "__main__":
    main()
