from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QLabel, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from .session_queue import GameSwatch, game_name
from .theme import COLORS, font, role
from .widgets import TextBaselineLayout, button, storage_gb

translate = QCoreApplication.translate


class ProcessedBar(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(90, 6)
        self.counts = (0, 0, 0)

    def set_counts(self, keep, discard, pending):
        self.counts = (keep, discard, pending)
        tooltip = translate("session_games", '{keep} Keep · {discard} Discard · {pending} Pending').format(keep=keep, discard=discard, pending=pending)
        self.setAccessibleName(tooltip)
        self.setToolTip(tooltip)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(COLORS["text_muted"]))
        keep, discard, pending = self.counts
        total = keep + discard + pending
        if total:
            kept = round(self.width() * keep / total)
            decided = round(self.width() * (keep + discard) / total)
            painter.fillRect(0, 0, kept, self.height(), QColor(COLORS["status_success"]))
            painter.fillRect(kept, 0, decided - kept, self.height(), QColor(COLORS["status_danger"]))


class GameTableName(QLabel):
    def __init__(self):
        super().__init__()
        self.name = ""
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    def set_name(self, text):
        self.name = text
        self.setAccessibleName(text)
        self.setToolTip(text)
        self.update_text()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_text()

    def update_text(self):
        self.setText(self.fontMetrics().elidedText(self.name, Qt.TextElideMode.ElideRight, self.width()))


class GamesRow(QWidget):
    HEIGHT = 23

    def __init__(self, kind="game"):
        super().__init__()
        self.kind = kind
        self.setFixedHeight(self.HEIGHT)
        layout = TextBaselineLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.swatch = GameSwatch("", {})
        if kind == "game":
            layout.addWidget(self.swatch)
        self.name = GameTableName()
        layout.addWidget(self.name, 1)
        self.in_session = self._number(72)
        self.pending = self._number(58)
        self.percentage = self._number(40)
        self.size = self._number(60)
        self.processed = ProcessedBar()
        self.bar_header = QLabel(translate("session_games", "Processed"))
        self.bar_header.setFixedWidth(self.processed.width())
        role(self.bar_header, "muted")
        for widget in (
            self.in_session, self.pending, self.bar_header if kind == "header" else self.processed,
            self.percentage, self.size,
        ):
            layout.addWidget(widget)
        counters = (self.in_session, self.pending, self.percentage, self.size)
        if kind == "header":
            layout.align_to(self.name, text=(*counters, self.bar_header))
        else:
            controls = (self.swatch, self.processed) if kind == "game" else (self.processed,)
            layout.align_to(self.name, text=counters, controls=controls)

        if kind == "header":
            role(self.name, "muted")
            self.name.set_name(translate("session_games", "Game"))
            for label, title in zip(
                (self.in_session, self.pending, self.percentage, self.size),
                (translate("session_games", "In session"), translate("session_games", "Pending"), "%", "GB"),
            ):
                role(label, "muted")
                label.setText(title)

    @staticmethod
    def _number(width):
        label = QLabel()
        label.setFixedWidth(width)
        label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return label

    def set_values(self, game, counts, in_session, size, palette):
        keep, discard, pending = (counts[key] for key in ("keep", "discard", "pending"))
        emphasized = self.kind == "total"
        self.swatch.game = game
        self.swatch.palette_tokens = palette
        self.swatch.update()
        role(self.name, "muted" if not in_session and not emphasized else "")
        self.name.setFont(font("md", "semibold" if emphasized else "regular"))
        self.name.set_name(translate("session_games", "All games") if emphasized else game_name(game))
        role(self.in_session, "sessionScopeCount" if in_session or emphasized else "muted")
        self.in_session.setText(str(in_session) if in_session or emphasized else "–")
        for label in (self.pending, self.percentage, self.size):
            role(label, "" if in_session or emphasized else "muted")
        self.pending.setText(str(pending))
        self.processed.set_counts(keep, discard, pending)
        total = keep + discard + pending
        self.percentage.setText(f"{(keep + discard) / total:.0%}" if total else "0%")
        self.size.setText(storage_gb(size).removesuffix(" GB"))


class SessionGamesTable(QWidget):
    COLLAPSED_ROWS = 5
    EXPANDED_VISIBLE_ROWS = 8

    def __init__(self):
        super().__init__()
        self.setObjectName("sessionGames")
        self.expanded = False
        self.display_rows = []
        self.snapshot = None
        self.scope_counts = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.heading = QLabel(translate("session_games", "Games"))
        self.heading.setFont(font("base", "semibold"))
        layout.addWidget(self.heading)
        self.header = GamesRow("header")
        layout.addWidget(self.header)
        self.scroll = QScrollArea()
        self.scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        role(body, "transparent")
        self.rows = QVBoxLayout(body)
        self.rows.setContentsMargins(0, 0, 0, 0)
        self.rows.setSpacing(0)
        self.scroll.setWidget(body)
        layout.addWidget(self.scroll)
        self.toggle = button("", self.toggle_rows)
        self.toggle.setObjectName("sessionGamesToggle")
        self.toggle.setProperty("navUtilityStyle", "ghost")
        layout.addWidget(self.toggle, 0, Qt.AlignmentFlag.AlignLeft)
        self.total = GamesRow("total")
        layout.addWidget(self.total)
        self.empty = QLabel(translate("session_games", "No available clips captured in this period."))
        role(self.empty, "muted")
        layout.addWidget(self.empty)
        self.disclosure = QLabel()
        role(self.disclosure, "muted")
        self.disclosure.setWordWrap(True)
        self.disclosure.hide()
        layout.addWidget(self.disclosure)

    def set_catalogue(self, total, rows, sizes, palette):
        self.snapshot = total, rows, sizes, palette

    def set_scope(self, scope_counts):
        self.scope_counts = scope_counts
        self.refresh_rows()

    def toggle_rows(self):
        self.expanded = not self.expanded
        self.refresh_rows()

    def refresh_rows(self):
        if self.snapshot is None:
            return
        total, rows, sizes, palette = self.snapshot
        counts = self.scope_counts
        sorted_rows = sorted(
            rows,
            key=lambda row: (
                row[0] == "Uncategorized", -counts.get(row[0], 0), -row[1]["pending"],
                -sum(row[1].values()), row[0].casefold(), row[0],
            ),
        )
        visible = sorted_rows if self.expanded else sorted_rows[:self.COLLAPSED_ROWS]
        while len(self.display_rows) < len(visible):
            row = GamesRow()
            self.display_rows.append(row)
            self.rows.addWidget(row)
        for row, (name, verdicts) in zip(self.display_rows, visible):
            game = "" if name == "Uncategorized" else name
            row.set_values(game, verdicts, counts.get(name, 0), sizes[name], palette)
            row.show()
        for row in self.display_rows[len(visible):]:
            row.hide()

        overflow = len(visible) > self.EXPANDED_VISIBLE_ROWS
        self.scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOn if overflow else Qt.ScrollBarPolicy.ScrollBarAlwaysOff,
        )
        self.scroll.setFixedHeight(min(len(visible), self.EXPANDED_VISIBLE_ROWS) * GamesRow.HEIGHT)
        gutter = self.scroll.verticalScrollBar().sizeHint().width() if overflow else 0
        for row in (self.header, self.total):
            row.layout().setContentsMargins(0, 0, gutter, 0)
            row.setVisible(bool(rows))
        self.scroll.setVisible(bool(rows))
        self.empty.setVisible(not rows)
        self.total.set_values("", total, sum(counts.values()), sum(sizes.values()), palette)
        remaining = len(rows) - self.COLLAPSED_ROWS
        self.toggle.setVisible(remaining > 0)
        self.toggle.setText(translate("session_games", "Show fewer") if self.expanded else translate("session_games", '+{remaining} more games').format(remaining=remaining))
