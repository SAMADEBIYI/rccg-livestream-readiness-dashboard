import socket
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import app

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture
def listener():
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(5)
    yield server.getsockname()[1]
    server.close()


def run_checks(at):
    next(b for b in at.button if b.label == "Run network checks").click()
    return at.run()


def test_check_device_results(listener):
    assert app.check_device(("", 80))[0] == "Not configured"
    assert app.check_device(("127.0.0.1", listener))[0] == "Pass"
    assert app.check_device(("127.0.0.1", 1))[0] == "Fail"
    assert app.check_device(("no.such.host.invalid", 80))[0] == "Fail"


def test_report_neutralizes_formulas():
    report = app.make_report("t", "Ready", "=cmd|' /C calc'!A0", "svc", "",
                             [("a", "b", "Pass", "d")], [("m", "", "Pass", "i")], "+1")
    assert "'=cmd" in report and "'+1" in report


def test_initial_state_is_incomplete():
    at = AppTest.from_file(APP_PATH, default_timeout=30).run()
    assert not at.exception
    assert any("Checks incomplete" in i.value for i in at.info)
    assert next(b for b in at.button if b.label == "Run network checks").disabled


def test_ready_after_all_checks_pass(listener):
    at = AppTest.from_file(APP_PATH, default_timeout=30).run()
    at.sidebar.text_input[2].set_value("127.0.0.1")
    at.sidebar.text_input[3].set_value("127.0.0.1")
    at.sidebar.number_input[0].set_value(listener)
    at.sidebar.number_input[1].set_value(listener)
    at.run()
    run_checks(at)
    for radio in at.radio:
        radio.set_value("Pass")
    at.run()
    assert not at.exception
    assert any(s.value == "Ready" for s in at.success)


def test_failure_flags_needs_attention(listener):
    at = AppTest.from_file(APP_PATH, default_timeout=30).run()
    at.sidebar.text_input[2].set_value("127.0.0.1")
    at.sidebar.number_input[0].set_value(1)
    at.run()
    run_checks(at)
    assert any(e.value == "Needs attention" for e in at.error)
