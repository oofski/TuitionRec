"""Auto-update UI glue (v0.0.2).

Runs the update check on a background thread so the offline-first app never
blocks on the network, and presents any available update with a link to the
installer download.
"""
from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import QThread, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QMessageBox

from .. import __version__
from ..updater import UpdateInfo, check_for_update


class UpdateCheckWorker(QThread):
    """Background worker that emits the UpdateInfo (or None) when finished."""

    done = pyqtSignal(object)

    def __init__(self, current_version: str = __version__, parent=None):
        super().__init__(parent)
        self._current_version = current_version

    def run(self) -> None:  # pragma: no cover - exercised via the UI
        self.done.emit(check_for_update(self._current_version))


def present_update(parent, info: Optional[UpdateInfo], *, manual: bool) -> None:
    """Show the result of an update check.

    `manual=True` (user clicked 'Check for Updates') also reports the
    up-to-date case; a silent startup check stays quiet when nothing is new.
    """
    if info is None:
        if manual:
            QMessageBox.information(
                parent, "Up to date",
                f"You're running the latest version (v{__version__}).",
            )
        return

    box = QMessageBox(parent)
    box.setWindowTitle("Update available")
    box.setIcon(QMessageBox.Icon.Information)
    box.setText(f"Version {info.version} is available (you have v{__version__}).")
    notes = info.notes.strip()
    if notes:
        box.setInformativeText(notes[:600])
    download_btn = box.addButton("Download…", QMessageBox.ButtonRole.AcceptRole)
    box.addButton("Later", QMessageBox.ButtonRole.RejectRole)
    box.exec()

    if box.clickedButton() is download_btn:
        target = info.installer_url or info.html_url
        if target:
            QDesktopServices.openUrl(QUrl(target))
