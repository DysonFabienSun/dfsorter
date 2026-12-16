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
        (0, 4, "Alpha"), (4, 4, None), (8, 4, ""), (12, 1, "Gamma"),
    ]
    assert [(part.start, part.count, part.game) for part in mixed.runs] == [
        (4, 2, "Beta"), (6, 1, "Gamma"), (7, 1, "Beta"),
    ]
    assert (mixed.first, mixed.last) == (day, day + timedelta(days=2))
    assert (uncategorized.first, uncategorized.last) == (None, None)
    assert trailing.runs == ()
    assert queue_segments([]) == ()


def test_queue_segments_merge_adjacent_single_game_runs():
    first = datetime(2026, 12, 10, tzinfo=timezone.utc)
    last = first + timedelta(days=1)
    segments = tuple(_merge_runs([
        QueueRun(0, 4, "Alpha", last, last),
        QueueRun(4, 1, "Alpha", first, first),
        QueueRun(5, 1, "Alpha", None, None),
    ], minimum=4))
    assert len(segments) == 1
    assert (segments[0].start, segments[0].count, segments[0].game) == (0, 6, "Alpha")
    assert (segments[0].first, segments[0].last) == (first, last)


def test_queue_segments_use_dated_extrema_for_runs_and_mixed_groups():
    first = datetime(2026, 10, 6, tzinfo=timezone.utc)
    middle = datetime(2026, 11, 30, tzinfo=timezone.utc)
    last = datetime(2026, 12, 15, tzinfo=timezone.utc)
    clips = [
        ("Alpha", None), ("Alpha", last), ("Alpha", first), ("Alpha", None),
        ("Beta", None), ("Gamma", last), ("Gamma", middle), ("Delta", first),
        ("Echo", None),
    ] + [("Foxtrot", None)] * 4

    run, mixed, undated = queue_segments(clips)
    assert (run.first, run.last) == (first, last)
    assert (mixed.first, mixed.last) == (first, last)
    assert [(part.first, part.last) for part in mixed.runs] == [
        (None, None), (middle, last), (first, first), (None, None),
    ]
    assert (undated.first, undated.last) == (None, None)
