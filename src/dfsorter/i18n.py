"""Load DFSorter and Qt translations before the first widget is created."""

import logging
import subprocess
import sys
from pathlib import Path

import PySide6
import yaml
from PySide6.QtCore import QCoreApplication, QLocale, QTranslator


class LocalizedValueError(ValueError):
    """Keep the source available for validation logic and English reports."""

    def __init__(self, context, source, **values):
        super().__init__(QCoreApplication.translate(context, source).format(**values))
        self.source = source
        self.source_message = source.format(**values)


def language_preference(value):
    return value if value in ("en", "zh_CN") else "system"


def read_settings(path):
    try:
        settings = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(settings, dict):
            raise ValueError(QCoreApplication.translate("i18n", "Settings must be a mapping"))
        return settings, None
    except FileNotFoundError:
        return {}, None
    except (OSError, ValueError, yaml.YAMLError) as error:
        return {}, error


def resolve_language(value):
    preference = language_preference(value)
    if preference == "system":
        return "zh_CN" if QLocale.system().language() == QLocale.Language.Chinese else "en"
    return preference


def active_language():
    application = QCoreApplication.instance()
    # Both installed translators belong to the only non-English UI language.
    return "zh_CN" if getattr(application, "dfsorter_translators", ()) else "en"


def lrelease_executable():
    # The Dev shortcut runs the base interpreter, so sys.executable has no venv Scripts folder.
    name = "lrelease.exe" if sys.platform == "win32" else "lrelease"
    bundled = Path(PySide6.__file__).parent / name
    if bundled.is_file():
        return bundled
    return Path(sys.executable).with_name(
        "pyside6-lrelease.exe" if sys.platform == "win32" else "pyside6-lrelease"
    )


def _compile_translation(source, target):
    source_mtime = source.stat().st_mtime_ns
    if target.is_file() and target.stat().st_mtime_ns >= source_mtime:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".tmp.qm")
    executable = lrelease_executable()
    try:
        subprocess.run(
            [str(executable), str(source), "-qm", str(temporary)],
            check=True,
            capture_output=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def install_translators(application, root, preference, *, bundle_root=None):
    from .app_paths import resource_path

    language = resolve_language(preference)
    if bundle_root is not None or getattr(sys, "frozen", False):
        catalogs = (
            bundle_root / "resources/i18n"
            if bundle_root is not None
            else resource_path("resources/i18n")
        )
        app_path = catalogs / "dfsorter_zh_CN.qm"
        qt_path = catalogs / "qtbase_zh_CN.qm"
    else:
        app_path = root / "cache/i18n/dfsorter_zh_CN.qm"
        qt_path = Path(PySide6.__file__).parent / "translations/qtbase_zh_CN.qm"
        try:
            _compile_translation(root / "i18n/dfsorter_zh_CN.ts", app_path)
        except (OSError, subprocess.SubprocessError) as error:
            logging.warning("Could not compile DFSorter translations: %s", error)
            if not app_path.is_file():
                return
            logging.warning("Using the previously compiled translations: %s", app_path)

    if language == "en":
        return
    app_translator = QTranslator(application)
    qt_translator = QTranslator(application)
    for translator, path in ((app_translator, app_path), (qt_translator, qt_path)):
        if not translator.load(str(path)):
            logging.warning("Could not load translation file %s. Using English.", path)
            return
    application.installTranslator(app_translator)
    application.installTranslator(qt_translator)
    application.dfsorter_translators = (app_translator, qt_translator)
