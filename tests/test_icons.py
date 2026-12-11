from PySide6.QtGui import QIcon

from dfsorter.theme import COLORS
from dfsorter.widgets import ICONS, _render_icon_pixmap


def eager_icon(name, color=None, fill=False, size=24, y_offset=0, right_padding=0, dpr=None):
    result = QIcon()
    source = (ICONS / f"{name}.svg").read_bytes()
    for mode, state, tint in [
        (QIcon.Mode.Normal, QIcon.State.Off, color or COLORS["text_secondary"]),
        (QIcon.Mode.Active, QIcon.State.Off, color or COLORS["text_primary"]),
        (QIcon.Mode.Normal, QIcon.State.On, color or COLORS["accent_default"]),
        (QIcon.Mode.Active, QIcon.State.On, color or COLORS["accent_hover"]),
        (QIcon.Mode.Disabled, QIcon.State.Off, COLORS["text_disabled"]),
        (QIcon.Mode.Disabled, QIcon.State.On, COLORS["text_disabled"]),
    ]:
        for scale in (dpr,) if dpr is not None else (1, 2, 3):
            pixmap = _render_icon_pixmap(source, tint, fill, size, y_offset, right_padding, scale)
            result.addPixmap(pixmap, mode, state)
    return result
