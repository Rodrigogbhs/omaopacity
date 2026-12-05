"""Behavior tests use temporary state and a deterministic local hyprctl double."""
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("omaopacity_backend", Path(__file__).resolve().parents[1] / "backend/omaopacity.py")
backend = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend)


class FakeHyprctl:
    def __init__(self):
        self.calls = []
        self.active = .93
        self.inactive = .81
        self.blur = False
        self.fail = None

    def __call__(self, argv, **kwargs):
        self.calls.append(argv)
        self.assert_options(kwargs)
        args = argv[1:]
        if self.fail:
            result = self.fail(args)
            if result is not None:
                return subprocess.CompletedProcess(argv, result.returncode, result.stdout.encode(), result.stderr.encode())
        output = "ok"
        if args[0] == "version":
            output = json.dumps({"tag": "v0.56.2"})
        elif args[0] == "getoption":
            key = args[1].replace(":", ".")
            if key.endswith("active_opacity") and not key.endswith("inactive_opacity"):
                output = json.dumps({"float": self.active})
            elif key.endswith("inactive_opacity"):
                output = json.dumps({"float": self.inactive})
            elif key.endswith("blur.enabled"):
                output = json.dumps({"bool": self.blur})
            else:
                output = "error: unknown option"
        elif args[0] == "activewindow":
            output = json.dumps({"class": "org.example.App"})
        elif args[0] == "--batch":
            output = "\n".join("ok" for _ in args[1].split(";"))
        return subprocess.CompletedProcess(argv, 0, output.encode(), b"")

    @staticmethod
    def assert_options(kwargs):
        assert kwargs == {"timeout": 2.5}


class BoundedCaptureTests(unittest.TestCase):
    @staticmethod
    def run_child(code, *, timeout=backend.TIMEOUT):
        return backend.run_bounded([sys.executable, "-c", code], timeout=timeout)

    def test_exact_limit_across_both_pipes_is_allowed(self):
        count = backend.MAX_BYTES // 2
        result = self.run_child(
            f"import os; os.write(2, b'b' * {count}); os.write(1, b'a' * {count})"
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"a" * count)
        self.assertEqual(result.stderr, b"b" * count)

    def test_overflow_from_either_pipe_and_combined_is_rejected(self):
        limit = backend.MAX_BYTES
        for stdout, stderr in ((limit + 1, 0), (0, limit + 1), (limit // 2, limit // 2 + 1)):
            with self.subTest(stdout=stdout, stderr=stderr):
                with self.assertRaises(backend.BackendError) as caught:
                    self.run_child(f"import os; os.write(2, b' ' * {stderr}); os.write(1, b' ' * {stdout})")
                self.assertEqual(caught.exception.code, "hyprctl-failed")
                self.assertIn("byte limit", caught.exception.detail)

    def test_timeout_with_open_pipes_and_after_eof(self):
        for close in ("", "os.close(1); os.close(2); "):
            with self.subTest(close=close):
                with self.assertRaises(subprocess.TimeoutExpired):
                    self.run_child(f"import os,time; {close}time.sleep(10)", timeout=0.2)

    def test_focused_window_metadata_obeys_budget_before_utf8_and_json(self):
        prefix = '{"class":"kitty","title":"'
        suffix = '"}'
        count = backend.MAX_BYTES - len(prefix) - len(suffix)
        for size in (count, count + 2):
            with self.subTest(size=size):
                # Each code point takes up two bytes, not one.
                code = (
                    f"import sys; sys.stdout.buffer.write({prefix.encode()!r} + "
                    f"'é'.encode('utf-8') * {size // 2} + {b'x' * (size % 2)!r} + {suffix.encode()!r})"
                )

                def run(argv, *, timeout):
                    self.assertEqual(argv, ["hyprctl", "activewindow", "-j"])
                    return self.run_child(code, timeout=timeout)

                ctl = backend.Hyprctl("lua", run)
                if size == count:
                    self.assertEqual(ctl.active_class(), "kitty")
                else:
                    with self.assertRaisesRegex(backend.BackendError, "byte limit"):
                        ctl.active_class()

    def test_invalid_utf8_is_an_error_before_json_parsing(self):
        def run(argv, *, timeout):
            return self.run_child("import os; os.write(1, bytes([255]))", timeout=timeout)

        with self.assertRaisesRegex(backend.BackendError, "Invalid UTF-8"):
            backend.Hyprctl("lua", run).active_class()


class BackendTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.fake = FakeHyprctl()
        self.environment = patch.dict(os.environ, {"HYPRLAND_INSTANCE_SIGNATURE": "test-session"})
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def run_action(self, action, **kwargs):
        ctl = backend.Hyprctl(kwargs.pop("backend", "lua"), self.fake)
        with backend.Store(self.home) as store:
            return backend.execute({"action": action, **kwargs}, store, ctl)

    def read(self):
        return json.loads((self.home / "omaopacity").read_text())

    def mutate_calls(self):
        return [a for a in self.fake.calls if a[1] in ("eval", "--batch")]

    def test_new_start_does_not_replace_theme(self):
        state = self.run_action("start")
        self.assertEqual((state["active"], state["inactive"]), (93, 81))
        self.assertFalse(self.mutate_calls())
        self.assertFalse(state["managed"])
        self.assertFalse(self.read()["managed"])

    def test_legacy_state_migration(self):
        (self.home / "omaopacity").write_text(json.dumps({"percent": 73, "lastNonFull": 65}))
        state = self.run_action("start")
        self.assertEqual((state["active"], state["inactive"], state["lastActive"], state["lastInactive"]), (73, 73, 65, 65))
        self.assertEqual(self.read()["version"], 2)
        self.assertEqual(state["baseline"]["active"], .93)

    def test_existing_format_preserves_last_pair_at_full(self):
        (self.home / "omaopacity").write_text(json.dumps({"active": 100, "inactive": 100, "lastActive": 83, "lastInactive": 72}))
        state = self.run_action("start")
        self.assertEqual((state["lastActive"], state["lastInactive"]), (83, 72))

    def test_legacy_backend_never_executes_lua(self):
        self.run_action("apply", backend="hyprlang", active=80, inactive=70)
        self.assertTrue(any(a[1] == "--batch" for a in self.fake.calls))
        self.assertFalse(any(a[1] == "eval" for a in self.fake.calls))
        self.assertTrue(any(a[2] == "decoration:active_opacity" for a in self.fake.calls if a[1] == "getoption"))

    def test_lua_uses_dot_getoption_and_one_config_mutation(self):
        self.run_action("apply", active=80, inactive=70)
        self.assertTrue(any(a[2] == "decoration.active_opacity" for a in self.fake.calls if a[1] == "getoption"))
        self.assertEqual(len(self.mutate_calls()), 1)
        self.assertIn("active_opacity = 0.8", self.mutate_calls()[0][2])

    def test_baseline_precedes_first_mutation_and_is_exact(self):
        self.fake.active, self.fake.inactive = .857143, .612345
        seen = []
        def observe(args):
            if args[0] == "eval":
                seen.append(self.read()["baseline"])
        self.fake.fail = observe
        self.run_action("apply", active=80, inactive=60)
        self.assertEqual(seen[0]["active"], .857143)
        state = self.run_action("restore")
        config = [a[2] for a in self.mutate_calls() if "hl.config" in a[2]][-1]
        self.assertIn("0.857143", config)
        self.assertIn("0.612345", config)
        self.assertTrue(state["paused"])

    def test_restore_pauses_reload_reapplication(self):
        self.run_action("apply", active=80, inactive=60)
        self.run_action("restore")
        count = len(self.mutate_calls())
        self.run_action("reapply", freshBaseline=True)
        self.assertEqual(count, len(self.mutate_calls()))

    def test_reload_recaptures_new_theme_baseline(self):
        self.run_action("apply", active=80, inactive=60)
        self.fake.active = .98
        self.run_action("reapply", freshBaseline=True)
        self.assertEqual(self.read()["baseline"]["active"], .98)

    def test_shell_restart_in_same_session_retains_baseline(self):
        self.run_action("apply", active=80, inactive=60)
        self.fake.active = .80
        state = self.run_action("start")
        self.assertEqual(state["baseline"]["active"], .93)

    def test_new_compositor_session_recaptures_baseline(self):
        self.run_action("apply", active=80, inactive=60)
        self.fake.active = .99
        with patch.dict(os.environ, {"HYPRLAND_INSTANCE_SIGNATURE": "new-session"}):
            state = self.run_action("start")
        self.assertEqual(state["baseline"]["active"], .99)

    def test_partial_failure_rolls_back_and_keeps_original_state(self):
        self.run_action("apply", active=80, inactive=60)
        count = [0]
        def fail(args):
            if args[0] == "eval" and "hl.config" in args[1]:
                count[0] += 1
                if count[0] == 1:
                    return subprocess.CompletedProcess(args, 0, "Lua error: cannot apply", "")
        self.fake.fail = fail
        with self.assertRaises(backend.BackendError):
            self.run_action("apply", active=50, inactive=40)
        self.assertEqual(self.read()["active"], 80)
        self.assertEqual(count[0], 2)
        self.assertEqual(self.read()["baseline"]["active"], .93)

    def test_legacy_batch_checks_every_reply(self):
        self.fake.fail = lambda args: subprocess.CompletedProcess(args, 0, "ok\ninvalid value", "") if args[0] == "--batch" else None
        with self.assertRaises(backend.BackendError):
            self.run_action("apply", backend="hyprlang", active=80, inactive=70)
        self.assertEqual(self.read()["active"], 93)

    def test_timeout_is_bounded_and_does_not_mutate_state(self):
        def timeout(args):
            raise subprocess.TimeoutExpired("hyprctl", backend.TIMEOUT)
        self.fake.fail = timeout
        with self.assertRaises(backend.BackendError) as caught:
            self.run_action("apply", active=80, inactive=70)
        self.assertEqual(caught.exception.code, "hyprctl-timeout")
        self.assertFalse((self.home / "omaopacity").exists())

    def test_missing_hyprctl(self):
        ctl = backend.Hyprctl("lua", lambda *_args, **_kwargs: (_ for _ in ()).throw(FileNotFoundError("hyprctl")))
        with self.assertRaises(backend.BackendError) as caught:
            ctl.snapshot("session")
        self.assertEqual(caught.exception.code, "hyprctl-unavailable")

    def test_nonfinite_and_boolean_inputs_are_rejected(self):
        for value in (float("nan"), float("inf"), True, "garbage", None):
            with self.subTest(value=value), self.assertRaises(backend.BackendError):
                self.run_action("apply", active=value, inactive=70)
        self.assertFalse(self.mutate_calls())

    def test_minimum_clamping(self):
        state = self.run_action("apply", active=0, inactive=200, settings={"min": 30})
        self.assertEqual((state["active"], state["inactive"]), (30, 100))

    def test_file_is_private_and_no_temporary_files_remain(self):
        self.run_action("apply", active=80, inactive=70)
        self.assertEqual(stat.S_IMODE((self.home / "omaopacity").stat().st_mode), 0o600)
        self.assertFalse(list(self.home.glob(".omaopacity-*")))

    def test_corrupt_state_is_not_overwritten(self):
        original = "{not json"
        (self.home / "omaopacity").write_text(original)
        with self.assertRaises(backend.BackendError):
            self.run_action("apply", active=80, inactive=70)
        self.assertEqual((self.home / "omaopacity").read_text(), original)
        self.assertFalse(self.fake.calls)

    def test_symlink_state_is_not_followed(self):
        target = self.home / "original"
        target.write_text("original")
        (self.home / "omaopacity").symlink_to(target)
        with self.assertRaises(OSError):
            self.run_action("status")
        self.assertEqual(target.read_text(), "original")

    def test_profiles_save_apply_delete_and_preferences(self):
        self.run_action("settings", preferences={"step": 3, "min": 25, "osd": False, "indicator": True})
        self.run_action("save-profile", name="Reading", active=85, inactive=65)
        state = self.run_action("profile", name="Reading")
        self.assertEqual((state["active"], state["inactive"]), (85, 65))
        self.assertEqual(state["preferences"]["step"], 3)
        self.assertFalse(self.run_action("delete-profile", name="Reading")["profiles"])

    def test_blur_checks_support_and_preserves_baseline(self):
        state = self.run_action("blur", enabled=True)
        self.assertTrue(state["blur"])
        self.assertFalse(state["baseline"]["blur"])
        self.run_action("restore")
        config = [a[2] for a in self.mutate_calls() if "hl.config" in a[2]][-1]
        self.assertIn("enabled = false", config)

    def test_app_rule_is_owned_escaped_and_reversible(self):
        state = self.run_action("app", **{"class": 'org.example.App+$()"', "active": 85, "inactive": 65})
        self.assertEqual(len(state["apps"]), 1)
        rule = self.mutate_calls()[-1][2]
        self.assertIn("__omaopacity_rules", rule)
        self.assertIn('focus = true }, opacity = "0.85 override 0.85 override"', rule)
        self.assertIn('focus = false }, opacity = "0.65 override 0.65 override"', rule)
        self.assertIn('org\\\\.example\\\\.App\\\\+\\\\$\\\\(\\\\)', rule)
        state = self.run_action("remove-app", **{"class": 'org.example.App+$()"'})
        self.assertFalse(state["apps"])
        self.assertIn("enabled = false", self.mutate_calls()[-1][2])

    def test_repeated_edits_share_bounded_rule_names(self):
        for step in range(230):
            self.run_action("app", **{
                "class": f"example.App{step % 10}",
                "settings": {"min": 5},
                "active": 5 + (step % 96),
                "inactive": 100 - (step % 96),
            })
        chunks = [call[2] for call in self.mutate_calls()]
        registered = set(re.findall(r'name = "([^"]+)"', "\n".join(chunks)))
        self.assertEqual(registered, {
            f"io.github.rodrigogbhs.omaopacity.v2.{focused}.{value}"
            for focused in (0, 1) for value in range(5, 101)
        })

    @unittest.skipUnless(shutil.which("lua5.4") or shutil.which("lua") or shutil.which("texlua"),
                         "Lua interpreter required for compositor lifecycle simulation")
    def test_rule_lifecycle_executes_without_growing_registrations_or_effects(self):
        # Mirror Hyprland 0.56: same name reuses the registration, match
        # properties are replaced, but effects are appended if supplied again.
        script = ["""
local registry = { legacy = { enabled = true }, foreign = { enabled = true } }
function registry.legacy:set_enabled(value) self.enabled = value end
__omaopacity_rules = {registry.legacy}
hl = { window_rule = function(def)
    local rule = registry[def.name]
    if not rule then
        rule = { effects = {} }
        registry[def.name] = rule
    end
    rule.enabled = def.enabled ~= false
    if def.match then
        rule.class = def.match.class
        rule.focus = def.match.focus
    end
    if def.opacity then table.insert(rule.effects, def.opacity) end
end }
local function check(expected, registered)
    local count, enabled = 0, 0
    for name, rule in pairs(registry) do
        if name ~= 'legacy' and name ~= 'foreign' then
            count = count + 1
            assert(#rule.effects == 1, 'effects accumulated')
            if rule.enabled then
                enabled = enabled + 1
                local want = assert(expected[name], 'unexpected active rule: '..name)
                assert(rule.focus == want[1] and rule.class == want[2] and rule.effects[1] == want[3])
            end
        end
    end
    local wanted = 0
    for _ in pairs(expected) do wanted = wanted + 1 end
    assert(enabled == wanted and count == registered)
    assert(registry.foreign.enabled and not registry.legacy.enabled)
end
local prefix = 'io.github.rodrigogbhs.omaopacity.v2.'
local a = {[prefix..'1.80'] = {true, '^(?:a)$', '0.80 override 0.80 override'},
           [prefix..'0.60'] = {false, '^(?:a)$', '0.60 override 0.60 override'}}
local b = {[prefix..'1.80'] = {true, '^(?:a|b)$', '0.80 override 0.80 override'},
           [prefix..'0.60'] = {false, '^(?:a|b)$', '0.60 override 0.60 override'}}
local changed = {[prefix..'1.95'] = {true, '^(?:a)$', '0.95 override 0.95 override'},
                 [prefix..'0.44'] = {false, '^(?:a)$', '0.44 override 0.44 override'}}
"""]

        def step(action, expected, **kwargs):
            first = len(self.mutate_calls())
            self.run_action(action, **kwargs)
            for _, _, code in self.mutate_calls()[first:]:
                script.append("do\n" + code + "\nend")
            script.append(expected)

        step("app", "check(a, 2)", **{"class": "a", "active": 80, "inactive": 60})
        step("app", "check(b, 2)", **{"class": "b", "active": 80, "inactive": 60})
        step("remove-app", "check(a, 2)", **{"class": "b"})
        for _ in range(10):
            step("app", "check(changed, 4)", **{"class": "a", "active": 95, "inactive": 44})
            step("app", "check(a, 4)", **{"class": "a", "active": 80, "inactive": 60})
            step("reapply", "check(a, 4)")
        step("restore", "check({}, 4)")
        step("app", "check(a, 4)", **{"class": "a", "active": 80, "inactive": 60})
        script.append("""
for name in pairs(registry) do
    if name ~= 'legacy' and name ~= 'foreign' then registry[name] = nil end
end
__omaopacity_pool = nil
""")
        step("reapply", "check(a, 2)")
        file = self.home / "test-rule-pool.lua"
        file.write_text("\n".join(script))
        lua = shutil.which("lua5.4") or shutil.which("lua") or shutil.which("texlua")
        result = subprocess.run([lua, str(file)], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_app_without_class_uses_active_window(self):
        state = self.run_action("app", active=85, inactive=65)
        self.assertIn("org.example.App", state["apps"])

    def test_legacy_apps_are_rejected_without_mutation(self):
        with self.assertRaises(backend.BackendError) as caught:
            self.run_action("app", backend="hyprlang", **{"class": "kitty", "active": 85, "inactive": 65})
        self.assertEqual(caught.exception.code, "unsupported-apps")
        self.assertFalse(self.mutate_calls())

    def test_restore_without_baseline_does_not_reload_compositor(self):
        state = self.run_action("restore")
        self.assertEqual(state["active"], 93)
        self.assertFalse(self.mutate_calls())

    def test_preferences_before_first_edit_preserve_theme_after_restart(self):
        self.run_action("start")
        state = self.run_action("settings", preferences={"step": 4})
        self.assertEqual((state["active"], state["inactive"]), (93, 81))
        self.assertFalse(state["managed"])
        self.run_action("start")
        self.assertFalse(self.mutate_calls())

    def test_save_profile_before_first_edit_captures_theme(self):
        state = self.run_action("save-profile", name="Theme")
        self.assertEqual(state["profiles"]["Theme"], {"active": 93, "inactive": 81})
        self.assertFalse(state["managed"])
        self.assertFalse(self.mutate_calls())

    def test_blur_first_does_not_change_theme_pair(self):
        state = self.run_action("blur", enabled=True)
        self.assertEqual((state["active"], state["inactive"]), (93, 81))

    def test_app_first_does_not_change_theme_pair(self):
        state = self.run_action("app", **{"class": "kitty", "active": 70, "inactive": 50})
        self.assertEqual((state["active"], state["inactive"]), (93, 81))
        self.assertFalse(any("hl.config" in a[2] for a in self.mutate_calls()))

    def test_own_applied_values_are_not_mistaken_for_new_theme(self):
        self.run_action("apply", active=80, inactive=60)
        self.fake.active, self.fake.inactive = .8, .6
        state = self.run_action("reapply", freshBaseline=True)
        self.assertEqual(state["baseline"]["active"], .93)

    def test_unknown_lua_acknowledgement_is_a_failure(self):
        self.fake.fail = lambda args: subprocess.CompletedProcess(args, 0, "rejected", "") if args[0] == "eval" else None
        with self.assertRaises(backend.BackendError):
            self.run_action("apply", active=80, inactive=60)
        self.assertEqual(self.read()["active"], 93)

    def test_markup_shaped_names_are_plain_data(self):
        name = '<img src="https://example.invalid/x">'
        state = self.run_action("save-profile", name=name, active=80, inactive=60)
        self.assertIn(name, state["profiles"])
        state = self.run_action("app", **{"class": name, "active": 80, "inactive": 60})
        self.assertIn(name, state["apps"])
        self.assertEqual(self.fake.calls[-1][0], "hyprctl")
        self.assertIn('class = "^', self.fake.calls[-1][2])

    def test_persistence_failure_after_apply_rolls_back_runtime(self):
        self.run_action("apply", active=80, inactive=60)
        original_save = backend.Store.save
        count = [0]
        def save(store, state):
            count[0] += 1
            if count[0] == 2:
                raise OSError("disk full")
            return original_save(store, state)
        with patch.object(backend.Store, "save", save), self.assertRaises(OSError):
            self.run_action("apply", active=50, inactive=40)
        self.assertEqual(self.read()["active"], 80)
        self.assertIn("active_opacity = 0.93", self.mutate_calls()[-1][2])

    def test_auto_backend_reads_provider_without_mutating(self):
        def status(args):
            if args[0] == "status":
                return subprocess.CompletedProcess(args, 0, '{"configProvider":"hyprlang"}', "")
        self.fake.fail = status
        self.run_action("apply", backend="auto", active=80, inactive=70)
        self.assertFalse(any(a[1] == "eval" for a in self.fake.calls))

    def test_unsupported_auto_backend_does_not_guess_by_version(self):
        self.fake.fail = lambda args: subprocess.CompletedProcess(args, 0, "unknown request", "") if args[0] == "status" else None
        with self.assertRaises(backend.BackendError):
            self.run_action("apply", backend="auto", active=80, inactive=70)
        self.assertFalse(self.mutate_calls())

    def test_lock_contention_is_bounded(self):
        with patch.object(backend.fcntl, "flock", side_effect=BlockingIOError), patch.object(backend.time, "monotonic", side_effect=[0, 3]):
            with self.assertRaises(backend.BackendError) as caught:
                with backend.Store(self.home):
                    pass
        self.assertEqual(caught.exception.code, "state-busy")

    def test_invalid_blur_capability_blocks_mutation(self):
        self.fake.fail = lambda args: subprocess.CompletedProcess(args, 0, "unknown option", "") if args[0] == "getoption" and args[1].endswith("blur.enabled") else None
        with self.assertRaises(backend.BackendError) as caught:
            self.run_action("blur", enabled=True)
        self.assertEqual(caught.exception.code, "unsupported-blur")
        self.assertFalse(self.mutate_calls())

    def test_paused_apps_resume_on_next_explicit_edit(self):
        self.run_action("app", **{"class": "kitty", "active": 80, "inactive": 60})
        self.run_action("restore")
        state = self.run_action("apply", active=90, inactive=70)
        self.assertFalse(state["paused"])
        self.assertIn('0.80 override', self.mutate_calls()[-1][2])

    def test_app_only_restart_does_not_pin_global_options(self):
        self.run_action("app", **{"class": "kitty", "active": 80, "inactive": 60})
        self.fake.active, self.fake.inactive = .97, .86
        self.fake.calls.clear()
        state = self.run_action("start")
        self.assertEqual((state["active"], state["inactive"]), (97, 86))
        self.assertFalse(state["globalManaged"])
        self.assertFalse(any("hl.config" in a[2] for a in self.mutate_calls()))

    def test_app_only_restore_leaves_external_global_values(self):
        self.run_action("app", **{"class": "kitty", "active": 80, "inactive": 60})
        self.fake.active, self.fake.inactive = .97, .86
        self.fake.calls.clear()
        state = self.run_action("restore")
        self.assertEqual((state["active"], state["inactive"]), (97, 86))
        self.assertFalse(any("hl.config" in a[2] for a in self.mutate_calls()))
        self.assertTrue(state["paused"])

    def test_blur_only_restart_and_restore_do_not_set_global_pair(self):
        self.run_action("blur", enabled=True)
        self.fake.active, self.fake.inactive = .97, .86
        self.fake.calls.clear()
        self.run_action("start")
        self.run_action("restore")
        for call in self.mutate_calls():
            self.assertNotIn("active_opacity", call[2])
            self.assertNotIn("inactive_opacity", call[2])

    def test_global_baseline_is_captured_when_global_ownership_begins(self):
        self.run_action("app", **{"class": "kitty", "active": 80, "inactive": 60})
        self.fake.active, self.fake.inactive = .97, .86
        state = self.run_action("apply", active=90, inactive=70)
        self.assertEqual((state["baseline"]["active"], state["baseline"]["inactive"]), (.97, .86))
        self.assertTrue(state["globalManaged"])

    def test_blur_baseline_is_captured_when_blur_ownership_begins(self):
        self.run_action("apply", active=90, inactive=70)
        self.fake.blur = True
        state = self.run_action("blur", enabled=False)
        self.assertTrue(state["baseline"]["blur"])

    def test_second_restore_does_not_override_subsequent_external_changes(self):
        self.run_action("apply", active=80, inactive=60)
        self.run_action("restore")
        self.fake.active, self.fake.inactive = .97, .86
        self.fake.calls.clear()
        state = self.run_action("restore")
        self.assertEqual((state["active"], state["inactive"]), (97, 86))
        self.assertFalse(self.mutate_calls())

    def test_app_does_not_report_saved_blur_as_current_after_external_change(self):
        self.run_action("blur", enabled=True)
        self.fake.blur = False
        state = self.run_action("app", **{"class": "kitty", "active": 80, "inactive": 60})
        self.assertFalse(state["currentBlur"])

    def test_fifo_state_is_rejected_without_waiting(self):
        os.mkfifo(self.home / "omaopacity")
        with self.assertRaises(backend.BackendError) as caught:
            self.run_action("status")
        self.assertEqual(caught.exception.code, "invalid-state")

    def test_invalid_utf8_state_is_preserved(self):
        (self.home / "omaopacity").write_bytes(b"\xff\xfe")
        with self.assertRaises(backend.BackendError) as caught:
            self.run_action("status")
        self.assertEqual(caught.exception.code, "invalid-state")
        self.assertEqual((self.home / "omaopacity").read_bytes(), b"\xff\xfe")

    def test_double_failure_global_keeps_recoverable_ownership(self):
        self.fake.fail = lambda args: subprocess.CompletedProcess(args, 0, "error: socket lost", "") if args[0] == "eval" else None
        with self.assertRaises(backend.BackendError):
            self.run_action("apply", active=80, inactive=60)
        recovery = self.read()
        self.assertFalse(recovery["globalManaged"])
        self.assertTrue(recovery["pending"]["global"])
        self.fake.fail = None
        self.fake.calls.clear()
        state = self.run_action("restore")
        self.assertIn("active_opacity = 0.93", self.mutate_calls()[0][2])
        self.assertFalse(any(state["pending"].values()))

    def test_double_failure_blur_keeps_recoverable_ownership(self):
        self.fake.fail = lambda args: subprocess.CompletedProcess(args, 0, "error: socket lost", "") if args[0] == "eval" else None
        with self.assertRaises(backend.BackendError):
            self.run_action("blur", enabled=True)
        self.assertTrue(self.read()["pending"]["blur"])
        self.fake.fail = None
        self.fake.calls.clear()
        self.run_action("restore")
        self.assertIn("enabled = false", self.mutate_calls()[0][2])
        self.assertNotIn("active_opacity", self.mutate_calls()[0][2])

    def test_double_failure_apps_keeps_recoverable_ownership(self):
        self.fake.fail = lambda args: subprocess.CompletedProcess(args, 0, "error: socket lost", "") if args[0] == "eval" else None
        with self.assertRaises(backend.BackendError):
            self.run_action("app", **{"class": "kitty", "active": 80, "inactive": 60})
        self.assertTrue(self.read()["pending"]["apps"])
        self.fake.fail = None
        self.fake.calls.clear()
        self.run_action("restore")
        self.assertIn("__omaopacity_rules", self.mutate_calls()[0][2])
        self.assertFalse(any("hl.config" in a[2] for a in self.mutate_calls()))

    def test_pending_recovery_blocks_reapplication_until_restore(self):
        self.fake.fail = lambda args: subprocess.CompletedProcess(args, 0, "error: socket lost", "") if args[0] == "eval" else None
        with self.assertRaises(backend.BackendError):
            self.run_action("apply", active=80, inactive=60)
        self.fake.fail = None
        self.fake.calls.clear()
        with self.assertRaises(backend.BackendError) as caught:
            self.run_action("start")
        self.assertEqual(caught.exception.code, "recovery-needed")
        self.assertFalse(self.mutate_calls())

    def test_successful_rollback_clears_recovery_journal(self):
        count = [0]
        def once(args):
            if args[0] == "eval":
                count[0] += 1
                if count[0] == 1:
                    return subprocess.CompletedProcess(args, 0, "error: transient", "")
        self.fake.fail = once
        with self.assertRaises(backend.BackendError):
            self.run_action("apply", active=80, inactive=60)
        self.assertFalse(any(self.read()["pending"].values()))

    def test_restore_relinquishes_global_and_blur_ownership(self):
        self.run_action("apply", active=80, inactive=60)
        self.run_action("blur", enabled=True)
        state = self.run_action("restore")
        self.assertFalse(state["globalManaged"])
        self.assertIsNone(state["blur"])
        self.fake.active, self.fake.inactive = .97, .86
        self.fake.calls.clear()
        self.run_action("app", **{"class": "kitty", "active": 70, "inactive": 50})
        self.assertFalse(any("hl.config" in a[2] for a in self.mutate_calls()))

    def test_paused_restart_follows_external_theme_without_mutating(self):
        self.run_action("apply", active=80, inactive=60)
        self.run_action("restore")
        self.fake.active, self.fake.inactive = .97, .86
        self.fake.calls.clear()
        state = self.run_action("start")
        self.assertEqual((state["active"], state["inactive"]), (97, 86))
        self.assertFalse(self.mutate_calls())

    def test_legacy_integer_blur_option_is_supported(self):
        def legacy(args):
            if args[0] == "getoption" and args[1].endswith("blur:enabled"):
                return subprocess.CompletedProcess(args, 0, '{"int":0}', "")
        self.fake.fail = legacy
        state = self.run_action("blur", backend="hyprlang", enabled=True)
        self.assertTrue(state["blur"])
        self.assertFalse(state["baseline"]["blur"])

    def test_missing_session_signature_blocks_runtime_mutation(self):
        with patch.dict(os.environ, clear=True), self.assertRaises(backend.BackendError) as caught:
            self.run_action("apply", active=80, inactive=60)
        self.assertEqual(caught.exception.code, "no-session")
        self.assertFalse(self.mutate_calls())

    def test_restore_after_first_start_persists_pause_without_runtime_changes(self):
        self.run_action("start")
        state = self.run_action("restore")
        self.assertTrue(state["paused"])
        self.assertTrue(self.read()["paused"])
        self.assertFalse(state["globalManaged"])
        self.assertIsNone(state["blur"])
        self.assertFalse(self.mutate_calls())
        self.assertTrue(self.run_action("start")["paused"])

    def test_restore_in_new_session_pauses_saved_adjustments_without_applying(self):
        self.run_action("apply", active=80, inactive=60)
        self.run_action("blur", enabled=True)
        self.run_action("app", **{"class": "kitty", "active": 70, "inactive": 50})
        self.fake.calls.clear()
        with patch.dict(os.environ, {"HYPRLAND_INSTANCE_SIGNATURE": "new-session"}):
            state = self.run_action("restore")
            self.assertTrue(state["paused"])
            self.assertFalse(state["globalManaged"])
            self.assertIsNone(state["blur"])
            self.assertIn("kitty", state["apps"])
            self.assertTrue(self.run_action("start")["paused"])
        self.assertFalse(self.mutate_calls())
        self.assertTrue(self.read()["paused"])

    def test_failed_transaction_journal_does_not_block_a_new_session(self):
        self.fake.fail = lambda args: subprocess.CompletedProcess(args, 0, "error: socket lost", "") if args[0] == "eval" else None
        with self.assertRaises(backend.BackendError):
            self.run_action("apply", active=80, inactive=60)
        self.assertTrue(self.read()["pending"]["global"])
        self.fake.fail = None
        self.fake.calls.clear()
        with patch.dict(os.environ, {"HYPRLAND_INSTANCE_SIGNATURE": "new-session"}):
            state = self.run_action("restore")
            self.assertTrue(state["paused"])
            self.assertFalse(any(state["pending"].values()))
            self.assertFalse(self.mutate_calls())
            self.assertTrue(self.run_action("start")["paused"])
            state = self.run_action("apply", active=85, inactive=65)
            self.assertFalse(state["paused"])
            self.assertEqual(state["baseline"]["session"], "new-session")

    def test_failed_transaction_in_new_session_can_start_without_restore(self):
        self.fake.fail = lambda args: subprocess.CompletedProcess(args, 0, "error: socket lost", "") if args[0] == "eval" else None
        with self.assertRaises(backend.BackendError):
            self.run_action("blur", enabled=True)
        self.fake.fail = None
        self.fake.calls.clear()
        with patch.dict(os.environ, {"HYPRLAND_INSTANCE_SIGNATURE": "new-session"}):
            state = self.run_action("start")
        self.assertFalse(any(state["pending"].values()))
        self.assertFalse(self.mutate_calls())


if __name__ == "__main__":
    unittest.main()
