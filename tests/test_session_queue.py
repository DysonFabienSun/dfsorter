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
