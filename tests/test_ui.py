"""UI smoke tests (offscreen): build the controller, pages and popup and drive them."""
import logging
import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint, QRect, QSize
from PySide6.QtWidgets import QApplication

from localwrite.config.settings import Settings, SettingsStore
from localwrite.core.correction_engine import CorrectionResult
from localwrite.core.diff import change_count, compute_diff
from localwrite.ui.popup import compute_position

SECRET = "my very private sentence about Zanzibar-7731"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def pump(app, seconds=0.3, until=None):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        if until and until():
            return True
        time.sleep(0.01)
    return until() if until else True


def test_compute_position_stays_on_screen():
    avail = QRect(0, 0, 1920, 1040)
    size = QSize(600, 400)
    p = compute_position(QPoint(1900, 1000), size, avail, "smart")
    assert p.x() + 600 <= 1920 and p.y() + 400 <= 1040 and p.y() >= 0
    p = compute_position(QPoint(100, 100), size, avail, "cursor")
    assert p.y() > 100  # below the anchor when there is room
    p = compute_position(QPoint(0, 0), size, avail, "bottom_right")
    assert p.x() == avail.right() - 600 - 12  # QRect.right() is left + width - 1


@pytest.fixture
def controller(app, tmp_path, monkeypatch):
    from localwrite import app_controller as ac

    monkeypatch.setenv("LOCALWRITE_HOME", str(tmp_path))
    store = SettingsStore(tmp_path / "settings.json")
    store.save(Settings(model="fake-model", first_run_complete=True))
    c = ac.AppController(app, store)
    yield c
    c.popup.hide()
    c.main_window.hide()


class FakeEngine:
    model = "fake-model"

    def correct(self, text, mode, custom="", temperature_boost=0.0, on_progress=None, cancel=None):
        if on_progress:
            on_progress("I have")
        time.sleep(0.05)
        return CorrectionResult(text, "I have an apple.", mode, "fake-model", 0.05)


def test_popup_states(app, controller):
    popup = controller.popup
    popup.set_context("grammar", "fake-model", can_replace=True, source_note="notepad")
    popup.show_loading("I has a apple.", "Correcting...")
    popup.show_near(QPoint(200, 200), "smart")
    pump(app, 0.2)
    assert popup.isVisible() and popup.status_row.isVisible()
    assert not popup.accept_btn.isEnabled()
    popup.update_stream("I have")
    ops = compute_diff("I has a apple.", "I have an apple.")
    popup.show_result(ops, change_count(ops))
    assert popup.accept_btn.isEnabled() and popup.copy_btn.isEnabled()
    assert "1 improvement" in popup.changes_chip.text()
    assert popup.model_chip.isHidden()  # the model name is never shown in the popup
    popup.show_error("AI error", "ConnectionError: refused", "Start Ollama")
    assert popup.error_panel.isVisible() and not popup.accept_btn.isEnabled()
    assert popup.error_title.text() == "AI error"
    # Only the short title: no hint, no technical details, no details link.
    assert popup.error_hint.isHidden() and popup.error_detail.isHidden() and popup.details_btn.isHidden()
    popup.set_context("grammar", "m", can_replace=False)
    popup.show_result(ops, 1)
    assert not popup.accept_btn.isVisible()  # clipboard source: no replace target


def test_popup_long_text_scrolls_and_resizes(app, controller):
    popup = controller.popup
    long_text = ("This is a fairly long sentence that keeps going. " * 120).strip()
    popup.set_context("grammar", "m", can_replace=True)
    popup.show_loading(long_text, "Working")
    popup.show_near(QPoint(100, 100), "smart")
    pump(app, 0.2)
    avail = popup.screen().availableGeometry()
    assert popup.height() <= avail.height()  # capped; the text scrolls inside
    popup.enter_manual_size()
    popup.resize(900, 700)
    pump(app, 0.1)
    assert popup.width() == 900 and popup.original_view.maximumHeight() > 1000


def test_pages_build_and_navigate(app, controller):
    mw = controller.main_window
    assert mw.PAGES == ("home", "assistant", "settings", "about")
    for key in mw.PAGES:
        mw.show_page(key)
        pump(app, 0.05)
        assert mw.stack.currentWidget() is mw.pages[key]
    page = mw.pages["settings"]
    s = page.collect()
    assert s.model == "fake-model"
    controller.apply_settings(s.copy(default_mode="casual"))
    assert controller.settings.default_mode == "casual"
    assert mw.pages["home"].tiles["casual"].property("selected") is True


def test_full_session_stores_nothing(app, controller, monkeypatch, tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    monkeypatch.setattr(controller, "make_engine", lambda *a, **k: FakeEngine())
    controller.start_session(SECRET, "grammar", None, "clipboard", anchor=QPoint(300, 300))
    assert pump(app, 3, until=lambda: controller._session and controller._session.result is not None)
    assert controller.popup.copy_btn.isEnabled()
    controller.retry_correction()
    assert pump(app, 3, until=lambda: controller._session.result is not None)
    controller.change_mode("professional")
    assert controller._session.mode_key == "professional"
    assert pump(app, 3, until=lambda: controller._session.result is not None)
    controller.close_popup()
    assert controller._session is None  # text discarded with the session
    # Privacy: the text never reaches a log record or any file in the data folder.
    assert SECRET not in caplog.text
    for f in tmp_path.rglob("*"):
        if f.is_file():
            assert SECRET.encode() not in f.read_bytes(), f
    assert not list(tmp_path.rglob("*.db"))


def test_assistant_page_correct_and_cancel(app, controller, monkeypatch):
    monkeypatch.setattr(controller, "make_engine", lambda *a, **k: FakeEngine())
    page = controller.main_window.pages["assistant"]
    page.editor.setPlainText("I has a apple.")
    page._run()
    assert pump(app, 3, until=lambda: page._result is not None)
    assert page.copy_btn.isEnabled()
    assert "improvement" in page.result_chip.text()
    page._use()
    assert page.editor.toPlainText() == "I have an apple."
    page._clear()
    assert page.editor.toPlainText() == ""


def fake_refresh(controller, models):
    """Replace the background Ollama status check with one that 'finds' ``models``."""
    from localwrite import app_controller as ac

    calls = []

    def refresh(url=None, quiet=False, then=None):
        calls.append(url)
        controller.ollama_status = ac.OllamaStatus("ok", "0.99.0", list(models))
        if models and (url is None or url == controller.settings.ollama_url):
            controller.auto_select_model(models)
        if then:
            then()
    controller.refresh_ollama = refresh
    return calls


def test_missing_model_shows_friendly_error(app, controller):
    from localwrite import app_controller as ac

    controller.ollama_status = ac.OllamaStatus("ok", "0.99.0", [])
    calls = fake_refresh(controller, [])
    controller.apply_settings(controller.settings.copy(model=""))
    controller.start_session("teh", "spelling", None, "clipboard", anchor=QPoint(10, 10))
    pump(app, 0.1)
    assert len(calls) == 1  # asked Ollama once before giving up
    assert controller.popup.error_panel.isVisible()
    assert controller.popup.error_title.text() == "AI error"


def test_missing_model_is_picked_from_ollama_on_shortcut(app, controller, monkeypatch):
    """Ollama installed (or a model pulled) after setup: the shortcut finds the model instead of 'AI error'."""
    from localwrite import app_controller as ac
    from localwrite.core.ollama_client import ModelInfo

    controller.ollama_status = ac.OllamaStatus("error", "", [])
    fake_refresh(controller, [ModelInfo("qwen2.5:3b")])
    monkeypatch.setattr(controller, "make_engine", lambda *a, **k: FakeEngine())
    controller.apply_settings(controller.settings.copy(model=""))
    controller.start_session("I has a apple.", "grammar", None, "clipboard", anchor=QPoint(10, 10))
    assert pump(app, 3, until=lambda: controller.popup.accept_btn.isEnabled() or controller.popup.copy_btn.isEnabled())
    assert not controller.popup.error_panel.isVisible()
    assert controller.settings.model == "qwen2.5:3b"
    assert SettingsStore(controller.store.path).load().model == "qwen2.5:3b"  # remembered for next launch


def test_auto_select_model_prefers_recommended_and_skips_embeddings(controller):
    from localwrite.core.ollama_client import ModelInfo

    controller.apply_settings(controller.settings.copy(model=""))
    assert not controller.auto_select_model([ModelInfo("nomic-embed-text")])
    assert controller.settings.model == ""
    assert controller.auto_select_model([ModelInfo("nomic-embed-text"), ModelInfo("mistral:7b"),
                                         ModelInfo("llama3.2:3b"), ModelInfo("qwen2.5:3b")])
    assert controller.settings.model == "qwen2.5:3b"
    controller.apply_settings(controller.settings.copy(model=""))
    assert controller.auto_select_model([ModelInfo("nomic-embed-text"), ModelInfo("mistral:7b")])
    assert controller.settings.model == "mistral:7b"


def test_auto_select_model_keeps_the_users_choice(controller):
    from localwrite.core.ollama_client import ModelInfo

    controller.apply_settings(controller.settings.copy(model="llama3.2:3b"))
    assert controller.auto_select_model([ModelInfo("qwen2.5:3b")])
    assert controller.settings.model == "llama3.2:3b"


def test_engine_failure_shows_only_ai_error(app, controller, monkeypatch):
    from localwrite.core.ollama_client import OllamaConnectionError

    class FailingEngine:
        model = "fake-model"

        def correct(self, *a, **k):
            raise OllamaConnectionError("Can't reach Ollama", "No server at http://127.0.0.1:11434", "Start Ollama")

    monkeypatch.setattr(controller, "make_engine", lambda *a, **k: FailingEngine())
    controller.start_session("teh text", "spelling", None, "clipboard", anchor=QPoint(10, 10))
    assert pump(app, 3, until=lambda: controller.popup.error_panel.isVisible())
    popup = controller.popup
    assert popup.error_title.text() == "AI error"
    assert popup.error_hint.isHidden() and popup.error_detail.isHidden() and popup.details_btn.isHidden()
    assert popup.retry_btn.isEnabled()


def test_model_change_is_used_for_next_request(app, controller):
    controller.set_model("qwen2.5:3b")
    assert controller.make_engine().model == "qwen2.5:3b"
    assert controller.store.load().model == "qwen2.5:3b"  # restored on next launch
    controller.set_model("llama3.2:3b")
    assert controller.make_engine().model == "llama3.2:3b"


def test_home_model_card_recommendation(app, controller):
    from localwrite.core.ollama_client import ModelInfo

    home = controller.main_window.pages["home"]
    controller.apply_settings(controller.settings.copy(model="llama3.2:3b"))
    controller.ollama_status = type(controller.ollama_status)("ok", "0.40.15", [ModelInfo("llama3.2:3b")])
    controller.status_changed.emit()
    assert "llama3.2:3b" in home.active_model.text()
    assert not home.rec_box.isHidden() and not home.rec_cmd.isHidden()  # qwen not installed: show command
    assert home.rec_cmd.field.text() == "ollama pull qwen2.5:3b"
    controller.ollama_status = type(controller.ollama_status)(
        "ok", "0.40.15", [ModelInfo("llama3.2:3b"), ModelInfo("qwen2.5:3b")])
    controller.status_changed.emit()
    assert home.rec_cmd.isHidden() and not home.rec_use.isHidden()  # installed: offer to switch
    home.rec_use.click()
    assert controller.settings.model == "qwen2.5:3b"
    assert home.rec_box.isHidden()
    # Empty model list: friendly info notice, no crash
    controller.ollama_status = type(controller.ollama_status)("ok", "0.40.15", [])
    controller.status_changed.emit()
    assert not home.no_models.isHidden()


def test_ai_error_is_identical_everywhere(app, controller, monkeypatch):
    from localwrite.core.errors import AI_ERROR
    from localwrite.core.ollama_client import OllamaTimeoutError

    class Failing:
        model = "fake-model"

        def correct(self, *a, **k):
            raise OllamaTimeoutError("The model took too long", "No answer in 90s", "Try a smaller model")

    monkeypatch.setattr(controller, "make_engine", lambda *a, **k: Failing())
    # Writing Assistant
    page = controller.main_window.pages["assistant"]
    page.editor.setPlainText("some text")
    page._run()
    assert pump(app, 3, until=lambda: not page.error_label.isHidden())
    assert page.error_label.label.text() == AI_ERROR
    assert page.result_view.isHidden()
    # Home page when Ollama is unreachable
    controller.ollama_status = type(controller.ollama_status)("error", "", [], AI_ERROR, "")
    controller.status_changed.emit()
    home = controller.main_window.pages["home"]
    assert not home.offline.isHidden() and home.offline_title.text() == AI_ERROR
    # Test buttons (Home/Settings) report the same message
    got = []
    controller.test_connection("http://127.0.0.1:9", lambda ok, msg: got.append((ok, msg)))
    assert pump(app, 8, until=lambda: got)
    assert got[0] == (False, AI_ERROR)


def test_update_notice_and_dismiss(app, controller):
    from localwrite.core.ollama_updates import UpdateInfo

    home = controller.main_window.pages["home"]
    controller.ollama_status = type(controller.ollama_status)("ok", "0.40.15", [])
    controller.ollama_update = UpdateInfo("0.40.15", "0.40.17", "local")
    controller.status_changed.emit()
    assert not home.update_notice.isHidden()
    assert "0.40.17" in home.update_text.text()
    controller.dismiss_ollama_update()
    assert home.update_notice.isHidden()
    assert controller.settings.dismissed_ollama_update == "0.40.17"


def test_icons_render(app, tmp_path):
    from localwrite.ui.icons import line_icon, render_app_icon, write_ico

    assert not render_app_icon(64, "disabled", live_dot=True).isNull()
    for name in ("home", "pen", "settings", "info", "shield", "server", "chip", "keyboard", "sparkle"):
        assert not line_icon(name).isNull()
    out = tmp_path / "a.ico"
    write_ico(str(out))
    assert out.read_bytes()[:4] == b"\x00\x00\x01\x00"


def test_localwrite_update_check_is_opt_in(app, controller, monkeypatch):
    from localwrite import app_controller as ac

    calls = []
    monkeypatch.setattr(ac, "check_app_update", lambda installed: calls.append(installed))
    assert not controller.settings.check_ollama_updates_online
    controller.check_app_update(force=True)
    pump(app, 0.2)
    assert calls == []  # off by default: no network request at all


def test_localwrite_update_notice(app, controller, monkeypatch):
    from localwrite import app_controller as ac
    from localwrite.core.app_updates import AppUpdate

    home = controller.main_window.pages["home"]
    assert home.app_update_notice.isHidden()
    monkeypatch.setattr(ac, "check_app_update", lambda installed: AppUpdate(installed, "99.0.0"))
    controller.apply_settings(controller.settings.copy(check_ollama_updates_online=True))
    assert pump(app, 3, until=lambda: controller.app_update is not None)
    assert not home.app_update_notice.isHidden()
    assert "LocalWrite 99.0.0 is available" in home.app_update_text.text()
    settings_page = controller.main_window.pages["settings"]
    assert "LocalWrite 99.0.0 is available" in settings_page.update_status.text()
    controller.dismiss_app_update()
    assert controller.settings.dismissed_app_update == "99.0.0"
    assert home.app_update_notice.isHidden()
    # Turning online checks off clears the notice state entirely.
    controller.apply_settings(controller.settings.copy(check_ollama_updates_online=False, dismissed_app_update=""))
    assert controller.app_update is None
