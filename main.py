"""Public CLAT study-notes website.

  python main.py daily                                               scheduled job: today's notes, plus the
                                                                     weekly handout on Sundays and the
                                                                     monthly one on the last day of a month
  python main.py generate [--date YYYY-MM-DD] [--force] [--reuse]   write data/days/<date>.json
  python main.py handout weekly|monthly [--end YYYY-MM-DD]           write data/handouts/<id>.json
  python main.py build                                               build the static site into dist/
  python main.py serve [--port 8000]                                 preview dist/ at http://localhost:8000
"""
import argparse
import functools
import http.server
import sys

from clatweb import config


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--date", help="date to write (default: today in India)")
    g.add_argument("--force", action="store_true", help="overwrite an existing day")
    g.add_argument("--reuse", action="store_true", help="reuse the cached AI output (layout testing)")
    h = sub.add_parser("handout")
    h.add_argument("kind", choices=["weekly", "monthly"])
    h.add_argument("--end", help="last day of the period (default: today)")
    h.add_argument("--force", action="store_true", help="overwrite an existing handout")
    sub.add_parser("daily")
    sub.add_parser("build")
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    if args.command == "daily":
        from datetime import timedelta
        from clatweb import generate, handouts
        generate.run()
        today = config.now_ist().date()
        if today.weekday() == 6:  # Sunday
            handouts.run("weekly")
        if (today + timedelta(days=1)).day == 1:  # last day of the month
            handouts.run("monthly")
    elif args.command == "generate":
        from clatweb import generate
        generate.run(args.date, force=args.force, reuse=args.reuse)
    elif args.command == "handout":
        from clatweb import handouts
        handouts.run(args.kind, args.end, force=args.force)
    elif args.command == "build":
        from clatweb import build
        build.run()
    elif args.command == "serve":
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(config.DIST_DIR))
        print(f"Serving {config.DIST_DIR} at http://localhost:{args.port}  (Ctrl+C to stop)")
        http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler).serve_forever()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
