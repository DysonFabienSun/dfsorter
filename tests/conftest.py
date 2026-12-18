import os
from pathlib import Path
from time import monotonic

import pytest

from dfsorter.catalogue import Catalogue
from dfsorter.config import Registry


def pytest_addoption(parser):
    parser.addoption(
        "--desktop", action="store_true", help="Use native Qt windows and enable desktop tests"
    )


def pytest_configure(config):
    config.addinivalue_line("markers", "desktop: requires a native Qt desktop window")
    if config.getoption("--desktop"):
        if _offscreen():
            os.environ.pop("QT_QPA_PLATFORM")
    else:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        if os.name == "nt" and _offscreen():
            # Offscreen Qt does not discover the Windows font directory on its own.
            fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
            if fonts.is_dir():
                os.environ.setdefault("QT_QPA_FONTDIR", str(fonts))


def _offscreen():
    return os.environ.get("QT_QPA_PLATFORM", "").split(":", 1)[0] in {"offscreen", "minimal"}


@pytest.fixture(autouse=True)
def isolated_recorder_detection(monkeypatch):
    monkeypatch.setattr("dfsorter.ui.detect_source_roots", lambda: {})
    monkeypatch.setattr("dfsorter.nvidia_profiles.driver_profile_index", lambda: {})


@pytest.fixture(autouse=True)
def english_application(monkeypatch):
    # Tests use English assertions regardless of the host's Windows language.
    monkeypatch.setattr("dfsorter.ui.install_translators", lambda *args: None)


def pytest_collection_modifyitems(items):
    if _offscreen():
        desktop_required = pytest.mark.skip(reason="Requires native Qt windows. Run with --desktop.")
        for item in items:
            if item.get_closest_marker("desktop") is not None:
                item.add_marker(desktop_required)


@pytest.fixture(scope="session", autouse=True)
def offscreen_close_hook():
    if os.name != "nt" or not _offscreen():
        yield
        return

    from dfsorter.ui import BlockedCloseBell

    # The offscreen Qt plugin has no HWND for the Windows close-message subclass.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(BlockedCloseBell, "__init__", lambda self, window: None)
        patch.setattr(BlockedCloseBell, "remove", lambda self: None)
        yield


@pytest.fixture
def close_window():
    def close(window, application):
        from PySide6.QtCore import QCoreApplication, QEvent
        from PySide6.QtTest import QTest

        window.close()
        deadline = monotonic() + 12
        while window.isVisible() and monotonic() < deadline:
            application.processEvents()
            QTest.qWait(20)
        assert not window.isVisible(), "Test window did not finish closing"
        application.processEvents()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        application.processEvents()

    return close


@pytest.fixture
def registry():
    return Registry(Path(__file__).resolve().parents[1] / "configs/shipped")


@pytest.fixture
def catalogue(tmp_path):
    return Catalogue(tmp_path / "application/data/catalogue.db")


@pytest.fixture
def clips(catalogue, tmp_path):
    root = tmp_path / "captures"
    root.mkdir()
    folder_id = catalogue.add_folder(root)
    found = []
    for number in range(3):
        path = root / f"clip-{number}.mp4"
        path.write_bytes(bytes(range(256)) * 100)
        found.append({"path": str(path), "game": "VALORANT"})
    catalogue.ingest(folder_id, found)
    return catalogue.clips()
