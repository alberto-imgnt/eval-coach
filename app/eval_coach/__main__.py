"""Command-line entry point: python -m eval_coach [--port N] [--home DIR] [--no-browser]."""
from __future__ import annotations

import argparse
import logging
import platform
import sys
import time
import webbrowser

from . import __version__, demo_access, diagbundle, diaglog, hostos, preflight
from .engine import Engine
from .lessons import LessonError, load_bundled
from .project import default_home
from .server import AppServer
from .terminal import TerminalManager

log = logging.getLogger(__name__)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="eval-coach", description="Learn to run evals with your own AI CLI.")
    parser.add_argument("--port", type=int, default=0, help="Port to use (default: a random free port).")
    parser.add_argument("--home", default=None,
                        help="Storage folder (default: " + hostos.default_home_label().replace("%", "%%") + ").")
    parser.add_argument("--no-browser", action="store_true", help="Print the URL but do not open a browser.")
    parser.add_argument("--python", default=None, help="Path of the Python that launched the app (the launcher sets this).")
    parser.add_argument("--custom-ai", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--diagnostics", action="store_true",
                        help="Save a diagnostic report (a zip you can share by hand) and exit, without starting the app.")
    parser.add_argument("--demo-hash-file", default=None, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    home = args.home or default_home()
    if args.diagnostics:
        return _diagnostics(home)
    diaglog.setup(home)
    diaglog.set_detail(diagbundle.load_detail(home))
    started = time.monotonic()
    try:
        course = load_bundled()
        demo_hash = demo_access.load_record(args.demo_hash_file) if args.demo_hash_file else None
        engine = Engine(home, TerminalManager(), lessons=course, custom_ai=args.custom_ai,
                        demo_hash=demo_hash)
    except LessonError as exc:
        diaglog.failure(log, "app.start_failed", exc, level=logging.ERROR, reason="course content")
        print(f"eval-coach could not load its course content: {exc}", file=sys.stderr)
        return 1

    engine.python_path = args.python or sys.executable
    engine.preflight.python_path = engine.python_path
    try:
        server = AppServer(engine, port=args.port)
    except OSError as exc:
        diaglog.failure(log, "app.start_failed", exc, level=logging.ERROR, reason="port", port=args.port)
        print(f"eval-coach could not listen on port {args.port}: {exc}", file=sys.stderr)
        return 1

    diaglog.event(log, "app.start", **_start_facts(engine, home, server.port))
    print(server.url, flush=True)
    if not args.no_browser:
        webbrowser.open(server.url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        engine.shutdown()
        server.server_close()
        diaglog.event(log, "app.stop", seconds=round(time.monotonic() - started, 1))
        diaglog.close()
    return 0


def _diagnostics(home):
    """--diagnostics: write the same report the Settings page does, with no server and no browser."""
    facts = {}
    try:
        facts = Engine(home, TerminalManager(), lessons=load_bundled()).diagnostics_facts()
    except Exception:  # the report must still work when the app's own state cannot be read
        pass
    try:
        path = diagbundle.export(home, facts)
    except diagbundle.BundleError as exc:
        print(f"eval-coach could not save the diagnostic report: {exc}", file=sys.stderr)
        return 1
    print(f"Diagnostic report saved: {path}")
    return 0


def _start_facts(engine, home, port):
    """What a support reader needs first; the home folder is masked by the logger."""
    facts = {"version": __version__, "os": platform.platform(), "python": platform.python_version(),
             "home": diaglog.mask_path(home), "port": port}
    try:
        exe = hostos.node_pin().exe_relative
        if (engine.home / "runtime" / "node").joinpath(*exe).is_file():
            facts["node"] = preflight.NODE_VERSION
        command = engine._ai_command()
        if command:
            facts["tool"] = command
            facts["model"] = engine.preflight.model_preference
    except Exception as exc:  # start-up facts are optional
        diaglog.failure(log, "app.start_facts_failed", exc)
    return facts


if __name__ == "__main__":
    sys.exit(main())
