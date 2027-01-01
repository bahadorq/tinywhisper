"""Use fake APIs only. Even the Windows smoke check never reads or writes a clipboard."""
import ctypes
import os
import queue
import sys
import time
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import text_injector as inject


class InjectorTests(unittest.TestCase):
    def setUp(self):
        self.user, self.kernel = Mock(), Mock()
        self.user.GetAsyncKeyState.return_value = 0
        self.user.GetClipboardSequenceNumber.return_value = 42
        self.user.GetForegroundWindow.return_value = 101
        self.user.SendInput.side_effect = lambda count, *_: count

        def gui_info(_, ptr):
            ptr._obj.active, ptr._obj.focus = 101, 102
            return True

        def process(hwnd, ptr):
            ptr._obj.value = os.getpid() if hwnd == 201 else os.getpid() + 1
            return 7

        def name(_, buf, size):
            buf.value = "Chrome_WidgetWin_1"
            return len(buf.value)

        self.user.GetGUIThreadInfo.side_effect = gui_info
        self.user.GetWindowThreadProcessId.side_effect = process
        self.user.GetClassNameW.side_effect = name
        self.focus = inject._focus(self.user)
        self.identity = (42, 1, 2)
        self.target = inject.Destination(self.focus, self.identity)
        self.patch("_setup_win32", return_value=(self.user, self.kernel))
        self.inspect = self.patch("_inspect_field", return_value=self.identity)

    def patch(self, name, **kwargs):
        handle = patch.object(inject, name, **kwargs)
        self.addCleanup(handle.stop)
        return handle.start()

    def dispatch(self, text="hello"):
        return inject._dispatch(text, self.target, time.monotonic() + 1)

    def test_one_unicode_batch_preserves_persian_joiner_and_surrogates(self):
        text = "می‌خواهم 🙂"
        self.assertIsNone(self.dispatch(text))
        self.user.SendInput.assert_called_once()
        count, events, width = self.user.SendInput.call_args.args
        self.assertEqual(width, ctypes.sizeof(inject._INPUT))
        raw = text.encode("utf-16-le")
        self.assertEqual(count, len(raw))
        for i in range(count):
            key = events[i].union.ki
            self.assertEqual(events[i].type, inject.INPUT_KEYBOARD)
            self.assertEqual(key.wVk, 0)
            self.assertEqual(key.wScan, int.from_bytes(raw[i & ~1:(i & ~1) + 2], "little"))
            self.assertEqual(key.dwFlags, 4 | (i % 2) * 2)

    def test_automatic_input_never_opens_or_snapshots_any_clipboard(self):
        for contents in (None, "plain", {"rich": 1, "text": 1}, {"image": 1}, {"files": 1},
                         {"bytes": 17 * 1024**2}, "locked"):
            with self.subTest(contents=contents):
                self.user.OpenClipboard.return_value = contents != "locked"
                self.user.GetClipboardData.return_value = contents
                self.assertIsNone(self.dispatch())
        self.user.OpenClipboard.assert_not_called()
        self.user.GetClipboardData.assert_not_called()
        self.user.EmptyClipboard.assert_not_called()
        self.user.SetClipboardData.assert_not_called()

    def test_control_characters_fail_closed(self):
        for control in ("\0", "\r", "\n", "\t", "\x1b", "\x7f", "\u2028", "\u2029"):
            self.assertTrue(self.dispatch("abc" + control + "def"))
        self.user.SendInput.assert_not_called()

    def test_different_window_process_control_or_clipboard_rejected_at_last_check(self):
        for field in ("window", "pid", "control", "control_pid", "clipboard_sequence"):
            with self.subTest(field=field), patch.object(
                inject, "_focus", side_effect=[self.focus, replace(self.focus, **{field: 999999})]
            ):
                self.assertTrue(self.dispatch())
        self.user.SendInput.assert_not_called()

    def test_browser_switch_with_same_hwnd_or_secure_field(self):
        for field_id in (None, (42, 1, 3)):
            self.inspect.return_value = field_id
            self.assertTrue(self.dispatch())
        self.user.SendInput.assert_not_called()

    def test_cancel_during_field_check_prevents_dispatch(self):
        def cancel(_):
            self.target.cancelled.set()
            return self.identity

        self.inspect.side_effect = cancel
        self.assertTrue(self.dispatch())
        self.user.SendInput.assert_not_called()

    def test_held_toggle_modifier_never_forced_up(self):
        self.user.GetAsyncKeyState.side_effect = lambda vk: 0x8000 if vk == 0x11 else 0
        self.assertTrue(inject._dispatch("abc", self.target, time.monotonic() - 1))
        self.user.SendInput.assert_not_called()
        self.user.GetAsyncKeyState.side_effect = [0x8000] + [0] * 14
        self.assertIsNone(self.dispatch("a"))
        self.user.SendInput.assert_called_once()
        self.assertEqual(self.user.SendInput.call_args.args[0], 2)

    def test_async_completion_reports_elevated_partial_and_exception_without_retry(self):
        for sent, expected in ((0, "blocked"), (1, "partial"), (OSError(), "unavailable")):
            result = queue.Queue()
            self.user.SendInput.reset_mock()
            self.user.SendInput.side_effect = [sent]
            inject.insert_text("test", self.target, result.put)
            self.assertIn(expected, result.get(timeout=2))
            self.user.SendInput.assert_called_once()
            self.user.OpenClipboard.assert_not_called()

    def test_unreadable_clipboard_sequence_or_no_focus_is_unsafe(self):
        self.user.GetClipboardSequenceNumber.return_value = 0
        self.assertIsNone(inject.capture_destination())
        self.user.GetClipboardSequenceNumber.return_value = 42
        self.user.GetForegroundWindow.return_value = 99
        self.assertIsNone(inject.capture_destination())
        self.user.GetGUIThreadInfo.side_effect = None
        self.user.GetGUIThreadInfo.return_value = False
        self.assertIsNone(inject.capture_destination())
        self.inspect.assert_not_called()

    def test_capture_binds_initial_identity_and_late_capture_cannot_send(self):
        with patch.object(inject.threading, "Thread") as thread:
            target = inject.capture_destination()
            self.assertEqual(target.focus, self.focus)
            self.assertIsNone(target.field_id)
            thread.call_args.kwargs["target"]()
            self.assertEqual(target.field_id, self.identity)
            with patch.object(inject.time, "monotonic", side_effect=[0, 1]):
                target = inject.capture_destination()
                thread.call_args.kwargs["target"]()
                self.assertIsNone(target.field_id)
        self.assertTrue(inject._dispatch("abc", target, time.monotonic() + 1))
        self.user.SendInput.assert_not_called()

    def test_native_password_and_read_only_styles_are_blocked(self):
        def name(_, buf, size):
            buf.value = "Edit"
            return 4

        self.user.GetClassNameW.side_effect = name
        for style in (0, 0x20, 0x800, 0x08000000):
            self.user.GetWindowLongW.return_value = style
            self.assertIsNone(inject._focus(self.user))
        self.user.GetWindowLongW.return_value = 0x50000000
        self.assertEqual(inject._focus(self.user).class_name, "edit")

    def test_ui_automation_requires_editable_nonpassword_and_stable_runtime_id(self):
        automation = Mock()
        element = automation.GetFocusedElement.return_value
        element.CurrentProcessId = self.focus.control_pid
        element.CurrentHasKeyboardFocus = element.CurrentIsEnabled = True
        element.CurrentControlType = 50004
        element.CurrentIsPassword = False
        element.GetRuntimeId.return_value = self.identity
        element.GetCurrentPropertyValueEx.return_value = False
        self.assertEqual(inject._field_id(automation, self.focus), self.identity)
        self.assertEqual(element.GetCurrentPropertyValueEx.call_args_list, [call(30019, True), call(30046, True)])
        for key, value in (("CurrentIsPassword", True), ("CurrentControlType", 50030),
                           ("CurrentHasKeyboardFocus", False), ("CurrentIsEnabled", False),
                           ("CurrentProcessId", 0)):
            with patch.object(element, key, value):
                self.assertIsNone(inject._field_id(automation, self.focus))
        for result in ([None], [True], [False, True], [False, object()]):
            element.GetCurrentPropertyValueEx.side_effect = result
            self.assertIsNone(inject._field_id(automation, self.focus))
        element.GetCurrentPropertyValueEx.side_effect = None
        automation.CompareElements.return_value = False
        self.assertIsNone(inject._field_id(automation, self.focus))


class ExplicitCopyTests(unittest.TestCase):
    def setUp(self):
        self.user, self.kernel = Mock(), Mock()
        self.memory = ctypes.create_string_buffer(128)
        self.kernel.GlobalLock.return_value = ctypes.addressof(self.memory)
        self.kernel.GlobalAlloc.return_value = 1234
        self.user.GetClipboardSequenceNumber.return_value = 123
        api = patch.object(inject, "_setup_win32", return_value=(self.user, self.kernel))
        api.start()
        self.addCleanup(api.stop)
        owner = patch.object(inject, "_window_process", return_value=os.getpid())
        self.owner = owner.start()
        self.addCleanup(owner.stop)

    def test_copy_prepares_before_mutation_and_transfers_ownership(self):
        text = "می‌خواهم"
        expected = (text + "\0").encode("utf-16-le")

        def empty():
            self.assertEqual(self.memory.raw[:len(expected)], expected)
            self.kernel.GlobalUnlock.assert_called_once_with(1234)
            return True

        self.user.EmptyClipboard.side_effect = empty
        self.assertTrue(inject.set_clipboard_text(text, 201))
        self.user.OpenClipboard.assert_called_once_with(201)
        self.user.SetClipboardData.assert_called_once_with(inject.CF_UNICODETEXT, 1234)
        self.user.CloseClipboard.assert_called_once()
        self.kernel.GlobalFree.assert_not_called()

    def test_no_null_or_foreign_owner(self):
        self.assertFalse(inject.set_clipboard_text("x", 0))
        self.owner.return_value = os.getpid() + 1
        self.assertFalse(inject.set_clipboard_text("x", 201))
        self.user.OpenClipboard.assert_not_called()

    def test_newer_copy_is_checked_under_lock(self):
        self.user.GetClipboardSequenceNumber.side_effect = [123, 124]
        self.assertFalse(inject.set_clipboard_text("x", 201))
        self.assertEqual(self.user.method_calls, [
            call.GetClipboardSequenceNumber(), call.OpenClipboard(201),
            call.GetClipboardSequenceNumber(), call.CloseClipboard()
        ])
        self.kernel.GlobalFree.assert_called_once_with(1234)

    def test_locked_clipboard_preparation_and_write_failures(self):
        for api, method in ((self.kernel, "GlobalAlloc"), (self.kernel, "GlobalLock"),
                            (self.user, "OpenClipboard"), (self.user, "EmptyClipboard"),
                            (self.user, "SetClipboardData")):
            self.user.reset_mock()
            self.kernel.reset_mock()
            with self.subTest(method=method), patch.object(api, method, return_value=0):
                self.assertFalse(inject.set_clipboard_text("x", 201))
                if method != "GlobalAlloc":
                    self.kernel.GlobalFree.assert_called_once_with(1234)
                if method not in ("EmptyClipboard", "SetClipboardData"):
                    self.user.EmptyClipboard.assert_not_called()
                else:
                    self.user.CloseClipboard.assert_called_once()


@unittest.skipUnless(sys.platform == "win32", "Windows UI Automation")
class WindowsBindingsTests(unittest.TestCase):
    def test_system_library_and_input_layout(self):
        inject.check_api()
