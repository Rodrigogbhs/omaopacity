#!/usr/bin/env python3
"""Local, serialized Hyprland transactions. No shell, network or config edits."""
from __future__ import annotations

import copy
import fcntl
import json
import math
import os
from pathlib import Path
import re
import selectors
import stat
import subprocess
import sys
import tempfile
import time

MAX_BYTES = 131072
MAX_APPS = 32
MAX_PROFILES = 12
TIMEOUT = 2.5


class BackendError(Exception):
    def __init__(self, code, detail=""):
        self.code = code
        self.detail = str(detail)[:600]
        super().__init__(self.detail or code)


def number(value, low=5, high=100):
    if isinstance(value, bool):
        raise BackendError("invalid-input", "Expected a finite number")
    try:
        value = float(value)
    except (ValueError, TypeError):
        raise BackendError("invalid-input", "Expected a finite number")
    if not math.isfinite(value):
        raise BackendError("invalid-input", "Expected a finite number")
    return max(low, min(high, int(math.floor(value + 0.5))))


def label(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 48 or any(ord(c) < 32 for c in value):
        raise BackendError("invalid-input", "Profile names must contain 1–48 printable characters")
    return value.strip()


def app_class(value):
    if not isinstance(value, str) or not value or len(value) > 255 or any(ord(c) < 32 for c in value):
        raise BackendError("invalid-input", "Invalid application class")
    return value


def preferences(value):
    if not isinstance(value, dict):
        raise BackendError("invalid-input", "Preferences must be an object")
    result = {}
    for key, item in value.items():
        if key in ("step", "min"):
            result[key] = number(item, 1 if key == "step" else 5, 100)
        elif key in ("osd", "indicator"):
            if not isinstance(item, bool):
                raise BackendError("invalid-input", "Expected a boolean preference")
            result[key] = item
        else:
            raise BackendError("invalid-input", "Unknown preference: " + key)
    return result


def defaults():
    return {"version": 2, "active": 100, "inactive": 100, "lastActive": 90,
            "lastInactive": 85, "profiles": {}, "apps": {}, "preferences": {},
            "blur": None, "currentBlur": None, "baseline": None, "paused": False, "managed": False, "globalManaged": False,
            "pending": {"global": False, "blur": False, "apps": False}}


def normalize(raw):
    if not isinstance(raw, dict):
        raise BackendError("invalid-state", "State must be a JSON object")
    state = defaults()
    for key, old in (("active", "percent"), ("inactive", "percent"),
                     ("lastActive", "lastNonFull"), ("lastInactive", "lastNonFull")):
        value = raw.get(key, raw.get(old, state[key]))
        state[key] = number(value)
    state["preferences"] = preferences(raw.get("preferences", {}))
    for name, pair in list(raw.get("profiles", {}).items())[:MAX_PROFILES]:
        name = label(name)
        state["profiles"][name] = {"active": number(pair["active"]), "inactive": number(pair["inactive"])}
    for name, pair in list(raw.get("apps", {}).items())[:MAX_APPS]:
        name = app_class(name)
        state["apps"][name] = {"active": number(pair["active"]), "inactive": number(pair["inactive"])}
    if raw.get("blur") is not None and not isinstance(raw["blur"], bool):
        raise BackendError("invalid-state", "Invalid saved blur")
    state["blur"] = raw.get("blur")
    state["currentBlur"] = raw.get("currentBlur") if isinstance(raw.get("currentBlur"), bool) else None
    state["paused"] = raw.get("paused") is True
    state["managed"] = raw.get("managed", any(key in raw for key in ("active", "percent"))) is True
    state["globalManaged"] = raw.get("globalManaged", state["managed"]) is True
    pending = raw.get("pending", {})
    if not isinstance(pending, dict):
        raise BackendError("invalid-state", "Invalid recovery journal")
    state["pending"] = {key: pending.get(key) is True for key in ("global", "blur", "apps")}
    baseline = raw.get("baseline")
    if baseline is not None:
        if not isinstance(baseline, dict) or not isinstance(baseline.get("session"), str):
            raise BackendError("invalid-state", "Invalid baseline")
        for key in ("active", "inactive"):
            value = baseline.get(key)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
                raise BackendError("invalid-state", "Invalid baseline opacity")
        if baseline.get("blur") is not None and not isinstance(baseline["blur"], bool):
            raise BackendError("invalid-state", "Invalid baseline blur")
        state["baseline"] = {k: baseline.get(k) for k in ("session", "active", "inactive", "blur")}
    return state


class Store:
    def __init__(self, state_home=None):
        self.directory = Path(state_home or os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
        self.path = self.directory / "omaopacity"
        self.exists = False

    def __enter__(self):
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        self.lock = os.open(str(self.path) + ".lock", flags, 0o600)
        if not stat.S_ISREG(os.fstat(self.lock).st_mode):
            os.close(self.lock)
            raise BackendError("invalid-state", "Lock path is not a regular file")
        deadline = time.monotonic() + 2
        while True:
            try:
                fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    os.close(self.lock)
                    raise BackendError("state-busy", "Another OmaOpacity transaction is still running")
                time.sleep(.05)
        return self

    def __exit__(self, *_):
        os.close(self.lock)

    def load(self):
        try:
            fd = os.open(self.path, os.O_RDONLY | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0))
        except FileNotFoundError:
            return defaults()
        self.exists = True
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            os.close(fd)
            raise BackendError("invalid-state", "State path is not a regular file")
        try:
            with os.fdopen(fd, "r", encoding="utf-8") as stream:
                content = stream.read(MAX_BYTES + 1)
            if len(content.encode()) > MAX_BYTES:
                raise BackendError("invalid-state", "State exceeds size limit")
            return normalize(json.loads(content))
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError) as exc:
            raise BackendError("invalid-state", str(exc)) from exc

    def save(self, state):
        if self.path.is_symlink():
            raise BackendError("state-write-failed", "Refusing a symbolic state file")
        content = json.dumps(state, ensure_ascii=False, allow_nan=False, sort_keys=True) + "\n"
        if len(content.encode()) > MAX_BYTES:
            raise BackendError("invalid-state", "State exceeds size limit")
        fd, path = tempfile.mkstemp(prefix=".omaopacity-", dir=self.directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(path, self.path)
            directory_fd = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
            self.exists = True
        finally:
            if os.path.exists(path):
                os.unlink(path)


def run_bounded(argv, *, timeout):
    """Drain both pipes concurrently under one raw-byte and time budget."""
    deadline = time.monotonic() + timeout
    output = (bytearray(), bytearray())
    remaining = MAX_BYTES
    with selectors.DefaultSelector() as selector, subprocess.Popen(
        argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    ) as proc:
        try:
            for index, pipe in enumerate((proc.stdout, proc.stderr)):
                selector.register(pipe, selectors.EVENT_READ, index)
            while selector.get_map():
                left = deadline - time.monotonic()
                if left <= 0:
                    raise subprocess.TimeoutExpired(argv, timeout)
                for key, _ in selector.select(left):
                    # A single extra byte distinguishes an exact-limit reply from overflow.
                    chunk = os.read(key.fd, min(8192, remaining + 1))
                    if not chunk:
                        selector.unregister(key.fileobj)
                    elif len(chunk) > remaining:
                        raise BackendError("hyprctl-failed", "Response exceeds byte limit")
                    else:
                        output[key.data].extend(chunk)
                        remaining -= len(chunk)
            returncode = proc.wait(timeout=max(0, deadline - time.monotonic()))
        finally:
            if proc.poll() is None:
                proc.kill()
    return subprocess.CompletedProcess(argv, returncode, bytes(output[0]), bytes(output[1]))


class Hyprctl:
    def __init__(self, backend="auto", runner=None):
        if backend not in ("auto", "lua", "hyprlang"):
            raise BackendError("invalid-input", "Invalid backend")
        self.backend = backend
        self.runner = runner or run_bounded
        self.capabilities = {}

    def command(self, *args, expect_json=False):
        try:
            result = self.runner(["hyprctl", *args], timeout=TIMEOUT)
        except subprocess.TimeoutExpired as exc:
            raise BackendError("hyprctl-timeout", "Hyprland did not respond within 2.5 seconds") from exc
        except OSError as exc:
            raise BackendError("hyprctl-unavailable", str(exc)) from exc
        try:
            output = result.stdout.decode("utf-8").strip()
            diagnostic = result.stderr.decode("utf-8").strip()
        except UnicodeDecodeError as exc:
            raise BackendError("hyprctl-failed", "Invalid UTF-8 from Hyprland") from exc
        # Some hyprctl versions report IPC/Lua failures with a zero exit status.
        if result.returncode != 0 or diagnostic or re.search(r"(?im)^(?:error|err:|unknown request|invalid |no such |couldn.t|failed|.*lua.*error)", output):
            raise BackendError("hyprctl-failed", diagnostic or output or "Command failed")
        if expect_json:
            try:
                return json.loads(output)
            except (ValueError, RecursionError) as exc:
                raise BackendError("hyprctl-failed", "Invalid JSON from Hyprland") from exc
        return output

    def detect(self):
        if self.backend == "auto":
            info = self.command("status", "-j", expect_json=True)
            provider = info.get("configProvider", "").lower() if isinstance(info, dict) else ""
            if provider not in ("lua", "hyprlang"):
                raise BackendError("unsupported-backend", "Pass backend=lua or backend=hyprlang; config provider could not be identified")
            self.backend = provider
        return self.backend

    def option(self, key, boolean=False):
        self.detect()
        name = "decoration." + key if self.backend == "lua" else "decoration:" + key.replace(".", ":")
        obj = self.command("getoption", name, "-j", expect_json=True)
        if not isinstance(obj, dict):
            raise BackendError("hyprctl-failed", "Unexpected option response")
        value = obj.get("bool", obj.get("int")) if boolean else obj.get("float")
        if boolean:
            if isinstance(value, bool):
                return value
            if value in (0, 1):
                return bool(value)
        elif not isinstance(value, bool) and isinstance(value, (float, int)) and math.isfinite(value) and 0 <= value <= 1:
            return float(value)
        raise BackendError("unsupported-option", name)

    def snapshot(self, session):
        snapshot = {"session": session, "active": self.option("active_opacity"), "inactive": self.option("inactive_opacity"), "blur": None}
        self.capabilities["global"] = True
        self.capabilities["apps"] = self.backend == "lua"
        self.capabilities["blur"] = False
        try:
            snapshot["blur"] = self.option("blur.enabled", True)
            self.capabilities["blur"] = True
        except BackendError:
            pass
        return snapshot

    def configure(self, active=None, inactive=None, blur=None):
        self.detect()
        if active is None and inactive is None and blur is None:
            return
        if self.backend == "lua":
            fields = []
            if active is not None:
                fields.append("active_opacity = " + repr(active))
            if inactive is not None:
                fields.append("inactive_opacity = " + repr(inactive))
            if blur is not None:
                fields.append("blur = { enabled = " + str(blur).lower() + " }")
            output = self.command("eval", "hl.config({ decoration = { " + ", ".join(fields) + " } })")
            if output != "ok":
                raise BackendError("hyprctl-failed", output or "Missing Lua acknowledgement")
        else:
            commands = []
            if active is not None:
                commands.append("keyword decoration:active_opacity " + repr(active))
            if inactive is not None:
                commands.append("keyword decoration:inactive_opacity " + repr(inactive))
            if blur is not None:
                commands.append("keyword decoration:blur:enabled " + str(blur).lower())
            output = self.command("--batch", "; ".join(commands))
            replies = [line.strip() for line in output.splitlines() if line.strip()]
            if len(replies) != len(commands) or any(line.lower() != "ok" for line in replies):
                raise BackendError("hyprctl-failed", output or "Missing batch acknowledgement")

    @staticmethod
    def literal(value):
        return json.dumps(value, ensure_ascii=False)

    def rules(self, apps):
        self.detect()
        if self.backend != "lua":
            if apps:
                raise BackendError("unsupported-apps", "Application rules require the Lua named-rule API")
            return
        # Hyprland retains disabled rules and appends effects when a name is
        # reused. Share immutable effects by focus/value (at most 2 * 96),
        # updating only the exact-class match lists of existing rules.
        groups = {}
        for name, pair in apps.items():
            for focused, key in ((True, "active"), (False, "inactive")):
                groups.setdefault((focused, pair[key]), []).append(re.escape(name))

        definitions = []
        for (focused, value), classes in sorted(groups.items()):
            rule_name = f"io.github.rodrigogbhs.omaopacity.v2.{int(focused)}.{value}"
            pattern = "^(?:" + "|".join(sorted(classes)) + ")$"
            alpha = f"{value / 100:.2f} override"
            # Two values preserve the existing fullscreen behavior: no override.
            opacity = f"{alpha} {alpha}"
            focus = "true" if focused else "false"
            definitions.append(
                f'{{ name = {self.literal(rule_name)}, match = {{ class = {self.literal(pattern)}, '
                f'focus = {focus} }}, opacity = {self.literal(opacity)} }}'
            )

        # The pool lives in the compositor's Lua state and resets on reload.
        # Mutating named rules via hl.window_rule schedules one refresh. Keep
        # installed entries even after disabling them so no effect is re-added.
        lua = """
local desired = { %s }
__omaopacity_pool = __omaopacity_pool or {}
local pool = __omaopacity_pool
local seen = {}
for _, rule in ipairs(desired) do
    seen[rule.name] = true
    local current = pool[rule.name]
    if current == nil then
        hl.window_rule(rule)
    elseif current ~= rule.match.class then
        hl.window_rule({name = rule.name, match = rule.match})
    end
    pool[rule.name] = rule.match.class
end
for name, current in pairs(pool) do
    if current and not seen[name] then
        hl.window_rule({name = name, enabled = false})
        pool[name] = false
    end
end
-- Disable the active 1.2.0 generation on a live upgrade; already-disabled
-- legacy registrations are discarded by the next normal config reload.
for _, rule in ipairs(__omaopacity_rules or {}) do rule:set_enabled(false) end
__omaopacity_rules = nil
""" % ", ".join(definitions)
        output = self.command("eval", lua)
        if output != "ok":
            raise BackendError("hyprctl-failed", output or "Missing Lua acknowledgement")

    def active_class(self):
        obj = self.command("activewindow", "-j", expect_json=True)
        return app_class(obj.get("class") if isinstance(obj, dict) else None)


def execute(request, store, ctl):
    if not isinstance(request, dict):
        raise BackendError("invalid-input", "Request must be an object")
    state = store.load()
    action = request.get("action", "status")
    session = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", "unknown-session")
    if state["baseline"] and state["baseline"]["session"] != session and any(state["pending"].values()):
        # Runtime effects from a terminated compositor cannot survive into a
        # different instance. Keep the desired state and discard its journal.
        state["pending"] = {key: False for key in ("global", "blur", "apps")}
        store.save(state)
    settings = request.get("settings", {})
    if not isinstance(settings, dict):
        raise BackendError("invalid-input", "Settings must be an object")
    minimum = number(state["preferences"].get("min", settings.get("min", 20)), 5, 100)
    ctl.detect()
    if action in ("settings", "save-profile") and not state["globalManaged"]:
        current = ctl.snapshot(session)
        state["active"] = number(current["active"] * 100)
        state["inactive"] = number(current["inactive"] * 100)
        state["currentBlur"] = current["blur"]
    if action == "settings":
        state["preferences"].update(preferences(request.get("preferences", {})))
        store.save(state)
        return state
    if action in ("save-profile", "delete-profile"):
        name = label(request.get("name"))
        if action == "delete-profile":
            state["profiles"].pop(name, None)
        else:
            if name not in state["profiles"] and len(state["profiles"]) >= MAX_PROFILES:
                raise BackendError("invalid-input", "At most 12 profiles are supported")
            state["profiles"][name] = {key: number(request.get(key, state[key]), minimum) for key in ("active", "inactive")}
        store.save(state)
        return state
    if action == "status":
        current = ctl.snapshot(session)
        if not state["globalManaged"] or state["paused"]:
            state["active"] = number(current["active"] * 100)
            state["inactive"] = number(current["inactive"] * 100)
        state["currentBlur"] = current["blur"]
        return state
    if action not in ("start", "reapply", "apply", "restore", "profile", "blur", "app", "remove-app"):
        raise BackendError("invalid-input", "Unknown action")
    if action != "restore" and any(state["pending"].values()):
        raise BackendError("recovery-needed", "Restore the saved baseline before making further adjustments")
    if action in ("start", "reapply") and state["paused"]:
        current = ctl.snapshot(session)
        state["active"] = number(current["active"] * 100)
        state["inactive"] = number(current["inactive"] * 100)
        state["currentBlur"] = current["blur"]
        store.save(state)
        return state
    if action in ("start", "reapply") and not state["managed"]:
        current = ctl.snapshot(session)
        state["active"] = number(current["active"] * 100)
        state["inactive"] = number(current["inactive"] * 100)
        state["currentBlur"] = current["blur"]
        store.save(state)
        return state
    snapshot = ctl.snapshot(session)
    if not state["globalManaged"]:
        state["active"] = number(snapshot["active"] * 100)
        state["inactive"] = number(snapshot["inactive"] * 100)
        state["currentBlur"] = snapshot["blur"]
    previous = copy.deepcopy(state)
    if action == "restore":
        if state["paused"] and not any(state["pending"].values()):
            state["active"] = number(snapshot["active"] * 100)
            state["inactive"] = number(snapshot["inactive"] * 100)
            state["currentBlur"] = snapshot["blur"]
            return state
        baseline = state["baseline"]
        if not baseline or baseline["session"] != session:
            # Nothing owned by this process exists in the current session.
            # Do not reload Hyprland or replace its theme just to restore.
            state["active"] = number(snapshot["active"] * 100)
            state["inactive"] = number(snapshot["inactive"] * 100)
            state["currentBlur"] = snapshot["blur"]
            state["paused"] = True
            state["globalManaged"] = False
            state["blur"] = None
            state["pending"] = {key: False for key in ("global", "blur", "apps")}
            store.save(state)
            return state
        owned_global = state["globalManaged"] or state["pending"]["global"]
        owned_blur = state["blur"] is not None or state["pending"]["blur"]
        try:
            ctl.configure(baseline["active"] if owned_global else None,
                          baseline["inactive"] if owned_global else None,
                          baseline["blur"] if owned_blur else None)
            ctl.rules({})
            state["paused"] = True
            state["active"] = number((baseline if owned_global else snapshot)["active"] * 100)
            state["inactive"] = number((baseline if owned_global else snapshot)["inactive"] * 100)
            state["currentBlur"] = baseline["blur"] if owned_blur else snapshot["blur"]
            # Restoration relinquishes global/blur ownership. Saved app
            # definitions remain paused until the next explicit adjustment.
            state["globalManaged"] = False
            state["blur"] = None
            state["pending"] = {key: False for key in ("global", "blur", "apps")}
            store.save(state)
        except (BackendError, OSError):
            try:
                ctl.configure(snapshot["active"] if owned_global else None,
                              snapshot["inactive"] if owned_global else None,
                              snapshot["blur"] if owned_blur else None)
                ctl.rules(previous["apps"])
            except BackendError:
                pass
            raise
        return state
    if action == "apply":
        state["globalManaged"] = True
        state["active"] = number(request.get("active"), minimum)
        state["inactive"] = number(request.get("inactive"), minimum)
    elif action == "profile":
        state["globalManaged"] = True
        name = label(request.get("name"))
        if name not in state["profiles"]:
            raise BackendError("invalid-input", "Profile does not exist")
        state.update({key: number(value, minimum) for key, value in state["profiles"][name].items()})
    elif action == "blur":
        if not isinstance(request.get("enabled"), bool):
            raise BackendError("invalid-input", "Blur must be a boolean")
        if not ctl.capabilities["blur"]:
            raise BackendError("unsupported-blur", "Blur is not supported by this compositor")
        state["blur"] = request["enabled"]
    elif action in ("app", "remove-app"):
        if not ctl.capabilities["apps"]:
            raise BackendError("unsupported-apps", "Application rules require the Lua named-rule API")
        name = app_class(request.get("class")) if request.get("class") is not None else ctl.active_class()
        if action == "remove-app":
            state["apps"].pop(name, None)
        else:
            if name not in state["apps"] and len(state["apps"]) >= MAX_APPS:
                raise BackendError("invalid-input", "At most 32 application rules are supported")
            state["apps"][name] = {key: number(request.get(key, state[key]), minimum) for key in ("active", "inactive")}
    if action in ("apply", "profile") and (state["active"] < 100 or state["inactive"] < 100):
        state["lastActive"], state["lastInactive"] = state["active"], state["inactive"]
    if session == "unknown-session":
        raise BackendError("no-session", "HYPRLAND_INSTANCE_SIGNATURE is required before changing the compositor")
    same_session = state["baseline"] and state["baseline"]["session"] == session
    looks_managed = (snapshot["active"] == previous["active"] / 100
                     and snapshot["inactive"] == previous["inactive"] / 100
                     and (previous["blur"] is None or snapshot["blur"] == previous["blur"]))
    # A pending adjustment can race the configreloaded signal. Do not mistake
    # our already applied values for a fresh theme baseline in that case.
    refresh = request.get("freshBaseline") is True and not looks_managed
    if not same_session or refresh:
        state["baseline"] = snapshot
    else:
        # Capture each field when we first take ownership, even if an app rule
        # or another field was managed earlier in this compositor session.
        if state["globalManaged"] and not previous["globalManaged"]:
            state["baseline"]["active"] = snapshot["active"]
            state["baseline"]["inactive"] = snapshot["inactive"]
        if state["blur"] is not None and previous["blur"] is None:
            state["baseline"]["blur"] = snapshot["blur"]
    configure_globals = state["globalManaged"] and (action in ("apply", "profile", "start", "reapply") or previous["paused"])
    configure_blur = state["blur"] if action in ("blur", "start", "reapply") or previous["paused"] else None
    # Persist the original state and baseline before touching the compositor.
    recovery = copy.deepcopy(previous)
    recovery["baseline"] = state["baseline"]
    manage_rules = action in ("start", "reapply", "app", "remove-app") or previous["paused"]
    recovery["pending"] = {"global": configure_globals, "blur": configure_blur is not None, "apps": manage_rules}
    store.save(recovery)
    try:
        ctl.configure(state["active"] / 100 if configure_globals else None,
                      state["inactive"] / 100 if configure_globals else None,
                      configure_blur)
        # Rules are reapplied after config reload and when changing the app set.
        if manage_rules:
            ctl.rules(state["apps"])
        state["paused"] = False
        state["managed"] = True
        state["pending"] = {key: False for key in ("global", "blur", "apps")}
        state["currentBlur"] = configure_blur if configure_blur is not None else snapshot["blur"]
        store.save(state)
    except (BackendError, OSError):
        try:
            ctl.configure(snapshot["active"] if configure_globals else None,
                          snapshot["inactive"] if configure_globals else None,
                          snapshot["blur"] if configure_blur is not None else None)
            if manage_rules:
                ctl.rules(previous["apps"] if not previous["paused"] else {})
            recovery["pending"] = {key: False for key in ("global", "blur", "apps")}
            store.save(recovery)
        except (BackendError, OSError):
            # The persisted baseline remains available for an explicit retry.
            pass
        raise
    return state


def main():
    ctl = None
    state = None
    try:
        raw = sys.argv[1] if len(sys.argv) == 2 else ""
        if len(raw.encode()) > MAX_BYTES:
            raise BackendError("invalid-input", "Request exceeds size limit")
        try:
            request = json.loads(raw)
        except (ValueError, RecursionError) as exc:
            raise BackendError("invalid-input", "Expected one JSON request argument") from exc
        if not isinstance(request, dict):
            raise BackendError("invalid-input", "Request must be an object")
        ctl = Hyprctl(request.get("backend", "auto"))
        with Store() as store:
            try:
                state = execute(request, store, ctl)
            except (BackendError, OSError):
                try:
                    state = store.load()
                except (BackendError, OSError):
                    pass
                raise
        response = {"ok": True, "state": state, "backend": ctl.backend, "capabilities": ctl.capabilities, "error": None}
    except (BackendError, OSError) as exc:
        response = {"ok": False, "state": state, "backend": ctl.backend if ctl else "auto", "capabilities": ctl.capabilities if ctl else {}, "error": getattr(exc, "code", "state-write-failed"), "detail": str(exc)[:600]}
    print(json.dumps(response, ensure_ascii=False, allow_nan=False))
    return 0 if response["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
