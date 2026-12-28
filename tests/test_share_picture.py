import pytest

from dfsorter.share_picture import NO_BARS, ORIGINAL, STRETCHED, Crop, Picture, detect_bars


@pytest.mark.parametrize("frame,sample,crop,stretch,native,web", [
    ((1728, 1080), Crop(1728, 972, 0, 54), True, False, (1728, 972), (1728, 972)),
    ((1682, 1080), Crop(1682, 1050, 0, 14), True, True, (1866, 1050), (1866, 1050)),
    ((1218, 720), Crop(1152, 680, 32, 20), True, True, (1208, 680), (1208, 680)),
    ((1920, 1080), Crop(1920, 816, 0, 132), True, False, (1920, 816), (1920, 816)),
    ((1920, 1080), Crop(488, 1080, 716, 0), True, False, (488, 1080), (488, 1080)),
    ((1920, 1080), Crop(1440, 1080, 240, 0), True, True, (1920, 1080), (1920, 1080)),
    ((1440, 1080), Crop(1440, 1080), False, True, (1920, 1080), (1920, 1080)),
    ((1152, 720), Crop(1152, 720), False, True, (1280, 720), (1280, 720)),
    ((1280, 960), Crop(1280, 960), False, True, (1706, 960), (1706, 960)),
    ((1920, 1440), Crop(1920, 1440), False, True, (2560, 1440), (1920, 1080)),
    ((2560, 1442), Crop(2560, 1442), False, False, (2560, 1442), (1916, 1080)),
])
def test_picture_choices(frame, sample, crop, stretch, native, web):
    picture = Picture.from_video(dict(zip(("width", "height"), frame)), [sample] * 3)
    assert picture.choices() == (ORIGINAL,) + (NO_BARS,) * crop + (STRETCHED,) * stretch
    assert picture.initial_choice(False) == (NO_BARS if crop else ORIGINAL)
    choice = picture.initial_choice(True)
    assert choice == (STRETCHED if stretch else picture.initial_choice(False))
    assert picture.output_size(choice, "native") == native
    assert picture.output_size(choice, "web_1080p") == web


@pytest.mark.parametrize("samples,expected", [
    ([Crop(180, 200, 0, 0)] * 5, None),
    ([Crop(198, 200, 1, 0)] * 5, None),
    ([Crop(180, 200, 5, 0)] * 5, None),
    ([Crop(180, 200, 10, 0)] * 2 + [None] * 3, None),
    ([Crop(180, 200, 10, 0)] * 3 + [None] * 2, Crop(180, 200, 10, 0)),
    ([Crop(180, 200, 10, 0)] * 4 + [Crop(200, 200)], None),
    ([Crop(178, 200, 11, 0)] * 5, Crop(180, 200, 10, 0)),
])
def test_bar_thresholds_and_union(samples, expected):
    assert detect_bars(200, 200, samples) == expected


def test_rotated_anamorphic_picture():
    video = {
        "width": 720, "height": 1080, "sample_aspect_ratio": "4:3",
        "side_data_list": [{"rotation": -90}],
    }
    picture = Picture.from_video(video, [Crop(960, 720, 60, 0)] * 5)
    assert picture.choices() == (ORIGINAL, NO_BARS)
    assert picture.output_size(ORIGINAL, "native") == (1080, 960)
    assert picture.output_size(NO_BARS, "native") == (960, 960)
    assert picture.output_size(ORIGINAL, "web_1080p") == (810, 720)


def test_anamorphic_stretch_eligibility():
    picture = Picture.from_video(
        {"width": 1440, "height": 1080, "sample_aspect_ratio": "4:3"}, [],
    )
    assert picture.choices() == (ORIGINAL,)


@pytest.fixture
def picture_clip(tmp_path):
    import shutil
    import subprocess

    if not shutil.which("ffmpeg"):
        pytest.skip("FFmpeg required")

    def generate(filtergraph, name="source.mp4", options=()):
        path = tmp_path / name
        subprocess.run([
            "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", filtergraph,
            "-t", "2", "-c:v", "libx264", "-threads", "2", *options, str(path),
        ], check=True, capture_output=True)
        return path

    return generate


@pytest.mark.parametrize("filtergraph,crop,options", [
    ("color=white:size=320x144:rate=25,pad=320:180:0:18", Crop(320, 144, 0, 18), ()),
    ("color=white:size=240x180:rate=25,pad=320:180:40:0", Crop(240, 180, 40, 0), ()),
    ("color=white:size=240x180:rate=25,pad=320:180:40:0", Crop(240, 180, 40, 0),
     ("-pix_fmt", "yuv420p10le")),
    ("color=white:size=320x180:rate=25", None, ()),
    ("color=black:size=320x180:rate=25", None, ()),
    ("color=white:size=320x144:rate=25,pad=320:180:0:18,"
     "drawbox=color=black:t=fill:enable='between(t,0.95,1.15)'", Crop(320, 144, 0, 18), ()),
])
def test_inspection_generated_clips(picture_clip, catalogue, filtergraph, crop, options):
    from dfsorter.picture_inspection import inspect_picture

    path = picture_clip(filtergraph, options=options)
    assert inspect_picture(path, catalogue).crop == crop
    assert len(catalogue.rows("SELECT * FROM picture_cache")) == 1


def test_picture_cache_survives_rescan_and_checks_changed_file(picture_clip, catalogue, monkeypatch):
    from dfsorter import picture_inspection as inspection

    path = picture_clip("color=white:size=240x180:rate=25,pad=320:180:40:0")
    picture = inspection.inspect_picture(path, catalogue)
    assert picture.crop == Crop(240, 180, 40, 0)
    size, mtime_ns = inspection.file_identity(path)
    catalogue.cache_media([{
        "path": str(path), "size": size, "mtime_ns": mtime_ns, "duration": 2,
        "created": None, "error": None, "inspected_at": 1,
    }], invalidated=[str(path)])
    with monkeypatch.context() as patch:
        patch.setattr(inspection, "probe", lambda *_: pytest.fail("Unexpected cache miss"))
        assert inspection.inspect_picture(path, catalogue) == picture
    picture_clip("color=white:size=320x180:rate=25")
    assert inspection.inspect_picture(path, catalogue).crop is None
    assert len(catalogue.rows("SELECT * FROM picture_cache")) == 1


def test_failed_and_canceled_inspections_are_not_cached(tmp_path, catalogue):
    from dfsorter.picture_inspection import inspect_picture

    path = tmp_path / "broken.mp4"
    path.write_bytes(b"broken")
    assert inspect_picture(path, catalogue) is None
    with pytest.raises(InterruptedError):
        inspect_picture(path, catalogue, cancelled=lambda: True)
    assert catalogue.rows("SELECT * FROM picture_cache") == []


@pytest.mark.parametrize("frame,padding,choice,quality,trim,expected", [
    ("1728x972", "pad=1728:1080:0:54", None, "native", False, (1728, 972)),
    ("1440x1080", "pad=1920:1080:240:0", None, "native", False, (1440, 1080)),
    ("1440x1080", "pad=1920:1080:240:0", STRETCHED, "native", False, (1920, 1080)),
    ("240x180", "pad=320:180:40:0", NO_BARS, "web_1080p", True, (240, 180)),
    ("240x180", "pad=320:180:40:0", STRETCHED, "web_1080p", True, (320, 180)),
    ("1440x1080", "null", STRETCHED, "native", False, (1920, 1080)),
])
def test_picture_share(picture_clip, tmp_path, catalogue, registry, frame, padding,
                       choice, quality, trim, expected):
    import subprocess

    from dfsorter.output import share_clip
    from dfsorter.picture_inspection import inspect_picture
    from dfsorter.share_picture import PictureRequest
    from dfsorter.sharing import probe

    source = picture_clip(f"color=white:size={frame}:rate=25,{padding}")
    picture = inspect_picture(source, catalogue) if choice else None
    clip = {"source_path": str(source), "in_ms": 400, "out_ms": 1200}
    target = share_clip(
        clip, registry, tmp_path / "shares", [], custom="picture", selected_range=trim,
        quality=quality, picture_request=PictureRequest(choice, picture), catalogue=catalogue,
    )
    info = probe(target)
    video = info["streams"][0]
    assert (video["width"], video["height"]) == expected
    assert float(info["format"]["duration"]) == pytest.approx(0.8 if trim else 2.0, abs=0.041)
    edges = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", target, "-vf", "format=gray", "-frames:v", "1",
        "-f", "rawvideo", "-",
    ])
    assert len(edges) == expected[0] * expected[1]
    assert min(edges) > 230


def test_hdr_picture_share(picture_clip, catalogue, tmp_path, registry):
    from subprocess import check_output

    from dfsorter.output import share_clip
    from dfsorter.picture_inspection import RULE_VERSION, file_identity
    from dfsorter.share_picture import PictureRequest
    from dfsorter.sharing import probe

    source = picture_clip(
        "color=white:s=240x180:r=25,pad=320:180:40:0",
        options=["-pix_fmt", "yuv420p10le", "-color_primaries", "bt2020",
                 "-x264-params", "colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc"],
    )
    catalogue.cache_picture(source, file_identity(source), 1, {
        "frame": {"width": 320, "height": 180, "x": 0, "y": 0},
        "x_scale": "1", "y_scale": "1", "crop": None,
    })
    target = share_clip(
        {"source_path": str(source)}, registry, tmp_path / "shares", [], custom="hdr",
        picture_request=PictureRequest(remember_stretch=True), catalogue=catalogue,
    )
    cached = catalogue.cached_picture(source, file_identity(source), RULE_VERSION)
    assert Crop(**cached["crop"]) == Crop(240, 180, 40, 0)
    result = probe(target)
    video = result["streams"][0]
    assert (video["width"], video["height"]) == (320, 180)
    assert video["color_transfer"] == "bt709"
    assert float(result["format"]["duration"]) == pytest.approx(2.0, abs=0.041)
    frame = check_output([
        "ffmpeg", "-v", "error", "-i", target, "-vf", "format=gray", "-frames:v", "1",
        "-f", "rawvideo", "-",
    ])
    assert len(frame) == 320 * 180
    assert min(frame) > 32


@pytest.mark.parametrize("quality", ["native", "web_1080p"])
def test_original_picture_request_keeps_encode_command(
    picture_clip, tmp_path, registry, monkeypatch, quality,
):
    from dfsorter import sharing
    from dfsorter.output import share_clip
    from dfsorter.share_picture import PictureRequest

    source = picture_clip("testsrc2=size=320x180:rate=25")
    commands = []
    run_process = sharing.run_process

    def record(arguments, *args, **kwargs):
        if "-c:v" in arguments:
            commands.append(arguments[:-1])
        return run_process(arguments, *args, **kwargs)

    monkeypatch.setattr(sharing, "run_process", record)
    for request in (None, PictureRequest(ORIGINAL)):
        share_clip(
            {"source_path": str(source)}, registry, tmp_path / "shares", [],
            custom="same", quality=quality, picture_request=request,
        )
        if request is None:
            baseline, commands = commands[:], []
    assert commands == baseline


def test_picture_worker_replaces_queue_and_cancels_on_close(monkeypatch):
    from threading import Event

    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from dfsorter import picture_worker

    app = QApplication.instance() or QApplication([])
    started = Event()
    release_first = Event()
    running_latest = Event()
    calls = []

    def inspect(path, catalogue, cancelled):
        calls.append(path)
        if path == "first":
            started.set()
            assert release_first.wait(2)
            return path
        running_latest.set()
        while not cancelled():
            Event().wait(0.01)
        raise InterruptedError()

    monkeypatch.setattr(picture_worker, "inspect_picture", inspect)
    worker = picture_worker.PictureWorker(None)
    results = []
    worker.ready.connect(lambda ticket, result: results.append((ticket, result)))
    try:
        worker.request(1, "first")
        assert started.wait(2)
        worker.request(2, "discarded")
        worker.request(3, "latest")
        release_first.set()
        for _ in range(100):
            if running_latest.is_set():
                break
            QTest.qWait(10)
        assert calls == ["first", "latest"]
        assert results == [(1, "first")]
    finally:
        worker.close()
    app.processEvents()
    assert results == [(1, "first")]
