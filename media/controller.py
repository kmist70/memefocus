"""Media controller: VLC preferred, Qt multimedia fallback.

Tries python-vlc first (best codec support). If libVLC is not installed,
falls back to PyQt6 QMediaPlayer which ships with the existing dependency.
Public API is unchanged: play(), stop(), chaos().
"""

from __future__ import annotations

import os
from typing import List

try:
    import vlc  # type: ignore
except Exception:
    vlc = None

try:
    from PyQt6.QtCore import Qt, QTimer, QUrl
    from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
    from PyQt6.QtMultimediaWidgets import QVideoWidget
    from PyQt6.QtWidgets import QApplication

    _QT_MEDIA = True
except Exception:
    _QT_MEDIA = False


# Quadrant geometry for chaos mode (fractions of screen: x, y, w, h)
_CHAOS_QUADS = [
    (0.0, 0.0, 0.5, 0.5),
    (0.5, 0.0, 0.5, 0.5),
    (0.0, 0.5, 0.5, 0.5),
    (0.5, 0.5, 0.5, 0.5),
]


class MediaController:
    """Play / stop media files. VLC preferred; Qt QMediaPlayer fallback.

    Usage:
        ctrl = MediaController()
        ctrl.play("/path/to/video.mp4")
        ctrl.stop()
    """

    def __init__(self) -> None:
        # --- VLC path ---
        self._vlc = vlc
        self._instance = None
        self._vlc_player = None
        self._vlc_chaos: List = []

        if self._vlc is not None:
            try:
                self._instance = self._vlc.Instance()
            except Exception:
                self._instance = None

        # --- Qt path ---
        self._qt_players: List[QMediaPlayer] = []
        self._qt_widgets: List[QVideoWidget] = []
        self._qt_audio: List[QAudioOutput] = []

    # ------------------------------------------------------------------
    # Backend selection
    # ------------------------------------------------------------------

    def _use_vlc(self) -> bool:
        return self._instance is not None

    def _use_qt(self) -> bool:
        return _QT_MEDIA and QApplication.instance() is not None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def play(self, path: str, loop: bool = False) -> bool:
        """Play a single media file. Returns True if playback started."""
        if not path or not os.path.exists(path):
            return False
        if self._use_vlc():
            return self._vlc_play(path, loop)
        if self._use_qt():
            return self._qt_play(path, loop)
        return False

    def stop(self) -> None:
        """Stop all active playback."""
        self._vlc_stop()
        self._qt_stop()

    def is_playing(self) -> bool:
        """Return True if any media is currently active/playing."""
        if self._use_vlc():
            try:
                if self._vlc_player is not None and self._vlc_player.is_playing():
                    return True
                for p in self._vlc_chaos:
                    if p.is_playing():
                        return True
            except Exception:
                pass
            return False
        for p in self._qt_players:
            try:
                if p.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
                    return True
            except Exception:
                pass
        return False

    def chaos(self, paths: List[str], count: int = 3, stagger: float = 0.15) -> None:
        """Layer multiple clips simultaneously for high-intensity feedback."""
        if not paths:
            return
        self.stop()
        if self._use_vlc():
            self._vlc_chaos_start(paths, count, stagger)
        elif self._use_qt():
            self._qt_chaos_start(paths, count, stagger)

    # ------------------------------------------------------------------
    # VLC implementation
    # ------------------------------------------------------------------

    def _vlc_play(self, path: str, loop: bool = False) -> bool:
        try:
            media = self._instance.media_new(path)
            player = self._instance.media_player_new()
            player.set_media(media)
            player.play()
            if loop:
                try:

                    def _on_end(ev, pl=player, m=media):
                        import threading
                        import time

                        def _restart():
                            time.sleep(
                                0.1
                            )  # Prevent infinite loop on invalid/empty media
                            try:
                                pl.stop()
                                pl.set_media(m)
                                pl.play()
                            except Exception:
                                pass

                        threading.Thread(target=_restart, daemon=True).start()

                    em = player.event_manager()
                    em.event_attach(self._vlc.EventType.MediaPlayerEndReached, _on_end)
                except Exception:
                    pass
            self._vlc_player = player
            return True
        except Exception:
            return False

    def _vlc_stop(self) -> None:
        try:
            if self._vlc_player is not None:
                self._vlc_player.stop()
        except Exception:
            pass
        for p in list(self._vlc_chaos):
            try:
                p.stop()
            except Exception:
                pass
        self._vlc_chaos = []

    def _vlc_chaos_start(self, paths: List[str], count: int, stagger: float) -> None:
        import threading

        self._vlc_chaos = []

        def spawn(path: str) -> None:
            try:
                m = self._instance.media_new(path)
                pl = self._instance.media_player_new()
                pl.set_media(m)
                pl.play()
                self._vlc_chaos.append(pl)
            except Exception:
                pass

        for i in range(count):
            t = threading.Timer(i * stagger, spawn, args=(paths[i % len(paths)],))
            t.daemon = True
            t.start()

    # ------------------------------------------------------------------
    # Qt multimedia implementation
    # ------------------------------------------------------------------

    def _make_video_widget(self, x: int, y: int, w: int, h: int) -> QVideoWidget:
        widget = QVideoWidget()
        widget.setWindowFlags(
            Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
        )
        widget.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        widget.setGeometry(x, y, w, h)
        return widget

    def _qt_play(self, path: str, loop: bool = False) -> bool:
        self._qt_stop()
        try:
            screen = QApplication.primaryScreen().geometry()
            w = int(screen.width() * 0.6)
            h = int(screen.height() * 0.6)
            x = (screen.width() - w) // 2
            y = (screen.height() - h) // 2

            widget = self._make_video_widget(x, y, w, h)
            player = QMediaPlayer()
            audio = QAudioOutput()
            audio.setVolume(1.0)  # Set volume to 100%
            player.setAudioOutput(audio)
            player.setVideoOutput(widget)
            player.setSource(QUrl.fromLocalFile(os.path.abspath(path)))

            if loop:

                def _on_qt_end(s, p=player):
                    if s == QMediaPlayer.MediaStatus.EndOfMedia:

                        def restart():
                            p.setPosition(0)
                            p.play()

                        # Prevent synchronous infinite loop on empty/broken media
                        QTimer.singleShot(100, restart)

                player.mediaStatusChanged.connect(_on_qt_end)

            widget.show()
            player.play()

            self._qt_players.append(player)
            self._qt_widgets.append(widget)
            self._qt_audio.append(audio)
            return True
        except Exception as e:
            print(f"[MemeFocus] Qt play failed: {e}")
            return False

    def _qt_stop(self) -> None:
        for p in list(self._qt_players):
            try:
                p.stop()
                p.deleteLater()
            except Exception:
                pass
        for w in list(self._qt_widgets):
            try:
                w.hide()
                w.deleteLater()
            except Exception:
                pass
        for a in list(self._qt_audio):
            try:
                a.deleteLater()
            except Exception:
                pass
        self._qt_players = []
        self._qt_widgets = []
        self._qt_audio = []

    def _qt_chaos_start(self, paths: List[str], count: int, stagger: float) -> None:
        screen = QApplication.primaryScreen().geometry()
        sw, sh = screen.width(), screen.height()

        def spawn(i: int, path: str) -> None:
            try:
                if i < len(_CHAOS_QUADS):
                    fx, fy, fw, fh = _CHAOS_QUADS[i]
                else:
                    fx, fy, fw, fh = 0.0, 0.0, 0.5, 0.5
                widget = self._make_video_widget(
                    int(fx * sw), int(fy * sh), int(fw * sw), int(fh * sh)
                )
                player = QMediaPlayer()
                audio = QAudioOutput()
                audio.setVolume(1.0)  # Set volume to 100%
                player.setAudioOutput(audio)
                player.setVideoOutput(widget)
                player.setSource(QUrl.fromLocalFile(os.path.abspath(path)))
                widget.show()
                player.play()
                self._qt_players.append(player)
                self._qt_widgets.append(widget)
                self._qt_audio.append(audio)
            except Exception as e:
                print(f"[MemeFocus] Qt chaos spawn {i} failed: {e}")

        for i in range(count):
            delay_ms = int(i * stagger * 1000)
            path = paths[i % len(paths)]
            QTimer.singleShot(delay_ms, lambda i=i, p=path: spawn(i, p))
