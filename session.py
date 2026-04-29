import threading
from typing import Callable, Optional

GRACE_PERIOD = 3.0


class SessionManager:
    def __init__(
        self,
        grace_period: float = GRACE_PERIOD,
        on_warning: Optional[Callable[[], None]] = None,
        on_punishment: Optional[Callable[[], None]] = None,
        on_clear: Optional[Callable[[], None]] = None,
    ) -> None:
        self.grace_period = grace_period
        self._on_warning = on_warning
        self._on_punishment = on_punishment
        self._on_clear = on_clear
        self._timer: Optional[threading.Timer] = None
        self._warning_active = False
        self._punishment_triggered = False
        self._lock = threading.Lock()

    def gaze_lost(self) -> None:
        with self._lock:
            if self._warning_active or self._punishment_triggered:
                return
            self._warning_active = True
            if self._on_warning:
                self._on_warning()
            self._timer = threading.Timer(self.grace_period, self._timeout)
            self._timer.daemon = True
            self._timer.start()

    def gaze_returned(self) -> None:
        with self._lock:
            if not self._warning_active and not self._punishment_triggered:
                return
            if self._timer:
                self._timer.cancel()
                self._timer = None
            self._warning_active = False
            self._punishment_triggered = False
        if self._on_clear:
            self._on_clear()

    def _timeout(self) -> None:
        with self._lock:
            self._timer = None
            self._warning_active = False
            self._punishment_triggered = True
        if self._on_punishment:
            self._on_punishment()

    def is_punished(self) -> bool:
        """Check if punishment has already been triggered in this distraction cycle."""
        with self._lock:
            return self._punishment_triggered

    def stop(self) -> None:
        with self._lock:
            if self._timer:
                self._timer.cancel()
                self._timer = None
            self._warning_active = False
            self._punishment_triggered = False
