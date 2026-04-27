import threading
from unittest.mock import MagicMock, patch, call

import pytest

from session import SessionManager


@pytest.fixture
def callbacks():
    return {
        "warning": MagicMock(),
        "punishment": MagicMock(),
        "clear": MagicMock(),
    }


@pytest.fixture
def session(callbacks):
    return SessionManager(
        grace_period=3.0,
        on_warning=callbacks["warning"],
        on_punishment=callbacks["punishment"],
        on_clear=callbacks["clear"],
    )


# ---------------------------------------------------------------------------
# gaze_lost — warning fires immediately
# ---------------------------------------------------------------------------


def test_gaze_lost_calls_on_warning(session, callbacks):
    with patch("session.threading.Timer") as mock_timer_cls:
        mock_timer_cls.return_value = MagicMock()
        session.gaze_lost()
    callbacks["warning"].assert_called_once()


def test_gaze_lost_starts_timer_with_grace_period(session):
    with patch("session.threading.Timer") as mock_timer_cls:
        mock_timer = MagicMock()
        mock_timer_cls.return_value = mock_timer
        session.gaze_lost()
    mock_timer_cls.assert_called_once_with(3.0, session._timeout)
    mock_timer.start.assert_called_once()


def test_gaze_lost_sets_warning_active(session):
    with patch("session.threading.Timer") as mock_timer_cls:
        mock_timer_cls.return_value = MagicMock()
        session.gaze_lost()
    assert session._warning_active is True


# ---------------------------------------------------------------------------
# gaze_lost idempotency — second call before timer fires does nothing
# ---------------------------------------------------------------------------


def test_gaze_lost_twice_does_not_double_trigger(session, callbacks):
    with patch("session.threading.Timer") as mock_timer_cls:
        mock_timer_cls.return_value = MagicMock()
        session.gaze_lost()
        session.gaze_lost()
    assert callbacks["warning"].call_count == 1
    assert mock_timer_cls.call_count == 1


# ---------------------------------------------------------------------------
# gaze_returned — cancels timer and fires on_clear
# ---------------------------------------------------------------------------


def test_gaze_returned_cancels_timer(session, callbacks):
    with patch("session.threading.Timer") as mock_timer_cls:
        mock_timer = MagicMock()
        mock_timer_cls.return_value = mock_timer
        session.gaze_lost()
        session.gaze_returned()
    mock_timer.cancel.assert_called_once()


def test_gaze_returned_calls_on_clear(session, callbacks):
    with patch("session.threading.Timer") as mock_timer_cls:
        mock_timer_cls.return_value = MagicMock()
        session.gaze_lost()
        session.gaze_returned()
    callbacks["clear"].assert_called_once()


def test_gaze_returned_resets_warning_active(session):
    with patch("session.threading.Timer") as mock_timer_cls:
        mock_timer_cls.return_value = MagicMock()
        session.gaze_lost()
        session.gaze_returned()
    assert session._warning_active is False


def test_gaze_returned_without_prior_lost_does_nothing(session, callbacks):
    session.gaze_returned()
    callbacks["clear"].assert_not_called()


# ---------------------------------------------------------------------------
# Timer expiry — punishment fires
# ---------------------------------------------------------------------------


def test_timeout_calls_on_punishment(session, callbacks):
    with patch("session.threading.Timer") as mock_timer_cls:
        mock_timer_cls.return_value = MagicMock()
        session.gaze_lost()

    session._timeout()
    callbacks["punishment"].assert_called_once()


def test_timeout_does_not_call_on_clear(session, callbacks):
    with patch("session.threading.Timer") as mock_timer_cls:
        mock_timer_cls.return_value = MagicMock()
        session.gaze_lost()

    session._timeout()
    callbacks["clear"].assert_not_called()


def test_timeout_resets_warning_active(session):
    with patch("session.threading.Timer") as mock_timer_cls:
        mock_timer_cls.return_value = MagicMock()
        session.gaze_lost()

    session._timeout()
    assert session._warning_active is False


# ---------------------------------------------------------------------------
# stop — cancels any running timer
# ---------------------------------------------------------------------------


def test_stop_cancels_timer(session):
    with patch("session.threading.Timer") as mock_timer_cls:
        mock_timer = MagicMock()
        mock_timer_cls.return_value = mock_timer
        session.gaze_lost()
        session.stop()
    mock_timer.cancel.assert_called_once()


def test_stop_when_no_timer_does_not_raise(session):
    session.stop()  # should not raise


def test_stop_resets_warning_active(session):
    with patch("session.threading.Timer") as mock_timer_cls:
        mock_timer_cls.return_value = MagicMock()
        session.gaze_lost()
        session.stop()
    assert session._warning_active is False


# ---------------------------------------------------------------------------
# After stop, gaze_lost can re-trigger
# ---------------------------------------------------------------------------


def test_gaze_lost_works_after_stop(session, callbacks):
    with patch("session.threading.Timer") as mock_timer_cls:
        mock_timer_cls.return_value = MagicMock()
        session.gaze_lost()
        session.stop()
        session.gaze_lost()
    assert callbacks["warning"].call_count == 2
