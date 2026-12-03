"""Local diagnostic log: JSON Lines in <home>/logs/eval-coach.log, size-rotated, redacted, never fatal.

Call sites pass event names and small attribute values (ids, codes, durations). Participant text, checker
output, terminal output and answer keys are never passed here; redaction is the second line of defense.
"""
from __future__ import annotations

import contextvars
import json
import logging
import logging.handlers
import re
import secrets
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path

LOG_DIR = "logs"
LOG_NAME = "eval-coach.log"
MAX_BYTES = 1_000_000
BACKUPS = 4  # the log plus four numbered files: five in all
MAX_TEXT = 500
MAX_TRACEBACK_LINES = 60
REDACTED = "[redacted]"

ROOT = "eval_coach"
RUN_ID = secrets.token_hex(6)

_request_id = contextvars.ContextVar("eval_coach_request_id", default=None)
_secrets = set()
_secrets_lock = threading.Lock()
_state = {"handler": None, "hooks": False}

_PATTERNS = (
    (re.compile(r"(?i)\b(token|t|access_token|api[_-]?key|key|secret|password)=[^&\s\"']+"), r"\1=" + REDACTED),
    (re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+"), "Bearer " + REDACTED),
    (re.compile(r"\b(?:sk|pk|ghp|gho|ghu|ghs|ghr|github_pat|xox[abprs]|AKIA|AIza)[-_]?[A-Za-z0-9_-]{12,}"), REDACTED),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+"), REDACTED),
)
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]")
_CONTROL_NAMES = {"\n": "\\n", "\r": "\\r", "\t": "\\t"}


def _profile_variants():
    try:
        home = str(Path.home())
    except (RuntimeError, OSError):
        return []
    if len(home) < 4:
        return []
    return [home, home.replace("\\", "/"), home.replace("/", "\\")]


def add_secret(value):
    """Register a value (such as the per-run token) that must never appear in the log."""
    if value and len(str(value)) >= 8:
        with _secrets_lock:
            _secrets.add(str(value))


def redact(text):
    text = str(text)
    with _secrets_lock:
        known = sorted(_secrets, key=len, reverse=True)
    for secret in known:
        text = text.replace(secret, REDACTED)
    for variant in _profile_variants():
        text = re.sub(re.escape(variant), "~", text, flags=re.IGNORECASE)
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def clean(value, limit=MAX_TEXT):
    """A redacted, length-capped string with control characters escaped, so one event is one line."""
    text = redact(value)
    text = _CONTROL.sub(lambda m: _CONTROL_NAMES.get(m.group(), "\\x%02x" % ord(m.group())), text)
    if len(text) > limit:
        text = text[:limit] + "..."
    return text


def mask_path(path):
    """A path with the user profile prefix replaced by ~."""
    return clean(path)


def _clean_value(value):
    if isinstance(value, bool) or value is None or isinstance(value, (int, float)):
        return value
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_clean_value(v) for v in list(value)[:50]]
    if isinstance(value, dict):
        return {clean(k, 80): _clean_value(v) for k, v in list(value.items())[:50]}
    return clean(value)


def new_request_id():
    value = secrets.token_hex(4)
    _request_id.set(value)
    return value


def clear_request_id():
    _request_id.set(None)


def request_id():
    return _request_id.get()


class JsonFormatter(logging.Formatter):
    def format(self, record):
        attrs = dict(getattr(record, "attrs", None) or {})
        if record.exc_info and record.exc_info[0] is not None:
            exc_type, exc, tb = record.exc_info
            attrs["exception"] = clean(f"{exc_type.__name__}: {exc}", 300)
            if tb is not None:
                import traceback
                lines = "".join(traceback.format_exception(exc_type, exc, tb)).splitlines()
                attrs["traceback"] = [clean(line, 300) for line in lines[-MAX_TRACEBACK_LINES:]]
        entry = {
            "ts": datetime.fromtimestamp(record.created, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
            "level": record.levelname,
            "event": clean(getattr(record, "event", None) or record.name, 120),
            "msg": clean(record.getMessage()),
            "run_id": RUN_ID,
        }
        rid = _request_id.get()
        if rid:
            entry["request_id"] = rid
        entry["attrs"] = _clean_value(attrs)
        return json.dumps(entry, ensure_ascii=False, separators=(",", ":"))


def get_logger(name=None):
    return logging.getLogger(ROOT if not name else name)


def event(log, name, level=logging.INFO, **attrs):
    """Record one named event with attributes."""
    try:
        log.log(level, name, extra={"event": name, "attrs": attrs})
    except Exception:  # logging must never break the app
        pass


def failure(log, name, exc=None, level=logging.WARNING, **attrs):
    """Record an exception that was handled: type and a redacted, capped message, plus a traceback."""
    try:
        exc = exc if exc is not None else sys.exc_info()[1]
        info = (type(exc), exc, exc.__traceback__) if exc is not None else None
        log.log(level, name, exc_info=info, extra={"event": name, "attrs": attrs})
    except Exception:
        pass


def log_dir(home):
    return Path(home) / LOG_DIR


def set_detail(detail):
    """"detailed" records DEBUG and up; anything else records INFO and up."""
    logging.getLogger(ROOT).setLevel(logging.DEBUG if detail == "detailed" else logging.INFO)


def setup(home, max_bytes=MAX_BYTES, backups=BACKUPS):
    """Start logging into <home>/logs. Returns the log path, or None when the folder cannot be used."""
    root = logging.getLogger(ROOT)
    root.setLevel(logging.INFO)
    root.propagate = False
    logging.raiseExceptions = False
    close()
    if not any(isinstance(h, logging.NullHandler) for h in root.handlers):
        root.addHandler(logging.NullHandler())  # keeps the stderr last-resort handler quiet
    path = None
    try:
        folder = log_dir(home)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / LOG_NAME
        handler = logging.handlers.RotatingFileHandler(str(path), maxBytes=max_bytes, backupCount=backups,
                                                       encoding="utf-8", delay=False)
        handler.setFormatter(JsonFormatter())
        root.addHandler(handler)
        _state["handler"] = handler
    except (OSError, ValueError):
        path = None
    install_hooks()
    return path


def close():
    handler = _state["handler"]
    _state["handler"] = None
    if handler is not None:
        logging.getLogger(ROOT).removeHandler(handler)
        try:
            handler.close()
        except Exception:
            pass


def install_hooks():
    if _state["hooks"]:
        return
    _state["hooks"] = True
    log = get_logger(ROOT + ".uncaught")
    previous_sys = sys.excepthook
    previous_thread = threading.excepthook

    def sys_hook(exc_type, exc, tb):
        try:
            log.critical("uncaught", exc_info=(exc_type, exc, tb), extra={"event": "uncaught.main", "attrs": {}})
        except Exception:
            pass
        previous_sys(exc_type, exc, tb)

    def thread_hook(args):
        try:
            name = getattr(args.thread, "name", None)
            log.critical("uncaught", exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
                         extra={"event": "uncaught.thread", "attrs": {"thread": name}})
        except Exception:
            pass
        previous_thread(args)

    sys.excepthook = sys_hook
    threading.excepthook = thread_hook
