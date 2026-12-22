"""replace_selection() clipboard handling, with the Windows APIs replaced by fakes.

Regression tests for issue #1: when LocalWrite falls back to "the corrected text is on
your clipboard", the clipboard must really hold the corrected text afterwards - the old
clipboard is restored *before* the fallback, never after it.
"""
from types import SimpleNamespace

import pytest

from localwrite.win import clipboard, keyboard_sim
from localwrite.win import text_replace as tr
from localwrite.win.text_replace import ReplaceOutcome, replace_selection

ORIGINAL = "I has a apple."
CORRECTED = "I have an apple."
OLD_CLIPBOARD = "something the user copied earlier"


class FakeClipboard:
    def __init__(self, text: str):
        self.text = text
        self.seq = 1

    def set_text(self, text, transient=False):
        self.text = text
        self.seq += 1

    def snapshot(self):
        return SimpleNamespace(text=self.text)

    def restore(self, snap):
        self.set_text(snap.text)

    def sequence_number(self):
        return self.seq


@pytest.fixture
def env(monkeypatch):
    fake = FakeClipboard(OLD_CLIPBOARD)
    target = SimpleNamespace(hwnd=100, app_label="Notepad", focus_hwnd=None)
    state = SimpleNamespace(clipboard=fake, target=target, foreground=100, selection=ORIGINAL, paste=None)

    monkeypatch.setattr(clipboard, "set_text", fake.set_text)
    monkeypatch.setattr(clipboard, "snapshot", fake.snapshot)
    monkeypatch.setattr(clipboard, "restore", fake.restore)
    monkeypatch.setattr(clipboard, "sequence_number", fake.sequence_number)
    monkeypatch.setattr(tr, "is_window_alive", lambda t: True)
    monkeypatch.setattr(tr, "focus_window", lambda t: True)
    monkeypatch.setattr(tr, "foreground_root", lambda: state.foreground)
    monkeypatch.setattr(tr, "copy_current_selection", lambda timeout: state.selection)
    monkeypatch.setattr(tr.time, "sleep", lambda s: None)
    monkeypatch.setattr(keyboard_sim, "wait_for_modifiers_released", lambda timeout: True)

    def send_paste():
        if state.paste is not None:
            state.paste()
    monkeypatch.setattr(keyboard_sim, "send_paste", send_paste)
    return state


def run(env, **kw):
    return replace_selection(env.target, ORIGINAL, CORRECTED, restore_delay_ms=0, **kw)


def test_success_pastes_and_restores_old_clipboard(env):
    pasted = []
    env.paste = lambda: pasted.append(env.clipboard.text)
    rr = run(env)
    assert rr.outcome is ReplaceOutcome.REPLACED
    assert pasted == [CORRECTED]
    assert env.clipboard.text == OLD_CLIPBOARD


def test_another_window_active_leaves_correction_on_clipboard(env):
    env.foreground = 999
    rr = run(env)
    assert rr.outcome is ReplaceOutcome.COPIED
    assert "on your clipboard" in rr.message
    assert env.clipboard.text == CORRECTED


def test_paste_failure_leaves_correction_on_clipboard(env):
    def fail():
        raise OSError("SendInput blocked")
    env.paste = fail
    rr = run(env)
    assert rr.outcome is ReplaceOutcome.COPIED
    assert "on your clipboard" in rr.message
    assert env.clipboard.text == CORRECTED


def test_selection_changed_leaves_correction_on_clipboard(env):
    env.selection = "different text"
    rr = run(env)
    assert rr.outcome is ReplaceOutcome.COPIED
    assert env.clipboard.text == CORRECTED


@pytest.mark.parametrize("restore", [True, False])
def test_fallback_without_verify_or_restore(env, restore):
    env.foreground = 999
    rr = run(env, verify=False, restore_clipboard=restore)
    assert rr.outcome is ReplaceOutcome.COPIED
    assert env.clipboard.text == CORRECTED
