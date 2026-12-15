from dataclasses import dataclass
from datetime import datetime
from itertools import groupby


@dataclass(frozen=True)
class QueueRun:
    start: int
    count: int
    game: str
    first: datetime | None
    last: datetime | None


@dataclass(frozen=True)
class QueueSegment:
    start: int
    count: int
    first: datetime | None
    last: datetime | None
    game: str | None = None
    runs: tuple[QueueRun, ...] = ()


def _merge_runs(runs, minimum):
    contiguous = []
    for run in runs:
        if contiguous and contiguous[-1].game == run.game:
            before = contiguous.pop()
            run = QueueRun(before.start, before.count + run.count, run.game, before.first, run.last)
        contiguous.append(run)

    for short, group in groupby(contiguous, key=lambda run: run.count < minimum):
        if short:
            parts = tuple(group)
            yield QueueSegment(
                parts[0].start, sum(run.count for run in parts), parts[0].first, parts[-1].last,
                runs=parts,
            )
        else:
            for run in group:
                yield QueueSegment(run.start, run.count, run.first, run.last, game=run.game)


def queue_segments(clips):
    """Build segments from (game, captured) pairs in pending library order."""
    runs = []
    start = 0
    for game, clips_of_game in groupby(clips, key=lambda clip: clip[0] or ""):
        dates = [captured for _game, captured in clips_of_game]
        runs.append(QueueRun(start, len(dates), game, dates[0], dates[-1]))
        start += len(dates)
    return tuple(_merge_runs(runs, minimum=4))
