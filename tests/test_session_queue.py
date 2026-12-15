from datetime import datetime, timedelta, timezone

from dfsorter.session_queue import QueueRun, _merge_runs, queue_segments
from dfsorter.theme import COLORS, game_color, game_palette


def test_palette_rank_stable():
    clips = [
        {"game": game}
        for game, count in [
            ("Bravo", 8), ("alpha", 8), ("Charlie", 7), ("Delta", 6),
            ("Echo", 5), ("Foxtrot", 4), ("Golf", 3), ("Hotel", 2), ("", 15),
        ]
        for _ in range(count)
    ]
    palette = game_palette(clips)
    assert list(palette) == ["alpha", "Bravo", "Charlie", "Delta", "Echo", "Foxtrot", "Golf"]
    assert [game_color(game, palette).name() for game in palette] == [
        COLORS[f"game_palette_{rank}"].lower() for rank in range(1, 8)
    ]
    filtered = [clip["game"] for clip in clips if clip["game"] in {"Hotel", "Golf", ""}]
    assert {game: game_color(game, palette).name() for game in filtered} == {
        "Golf": COLORS["game_palette_7"].lower(),
        "Hotel": COLORS["game_other"].lower(),
        "": COLORS["game_uncategorized"].lower(),
    }


def test_queue_segments_group_short_runs_in_library_order():
    day = datetime(2026, 12, 10, tzinfo=timezone.utc)
    clips = [("Alpha", day)] * 4 + [("Beta", day)] * 2
    clips += [("Gamma", day + timedelta(days=1)), ("Beta", day + timedelta(days=2))]
    clips += [("", None)] * 4 + [("Gamma", None)]
    alpha, mixed, uncategorized, trailing = queue_segments(clips)
    assert [(item.start, item.count, item.game) for item in (alpha, mixed, uncategorized, trailing)] == [
        (0, 4, "Alpha"), (4, 4, None), (8, 4, ""), (12, 1, None),
    ]
    assert [(part.start, part.count, part.game) for part in mixed.runs] == [
        (4, 2, "Beta"), (6, 1, "Gamma"), (7, 1, "Beta"),
    ]
    assert (mixed.first, mixed.last) == (day, day + timedelta(days=2))
    assert (uncategorized.first, uncategorized.last) == (None, None)
    assert queue_segments([]) == ()


def test_queue_segments_merge_adjacent_single_game_runs():
    first = datetime(2026, 12, 10, tzinfo=timezone.utc)
    last = first + timedelta(days=1)
    segments = tuple(_merge_runs([
        QueueRun(0, 1, "Alpha", first, first),
        QueueRun(1, 4, "Alpha", first, last),
    ], minimum=4))
    assert len(segments) == 1
    assert (segments[0].start, segments[0].count, segments[0].game) == (0, 5, "Alpha")
    assert (segments[0].first, segments[0].last) == (first, last)
