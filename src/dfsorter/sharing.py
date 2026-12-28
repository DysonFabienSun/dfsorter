import json
import logging
import os
import subprocess
import tempfile
from pathlib import Path

from PySide6.QtCore import QCoreApplication

from .app_paths import tool
from .color import BT2390_ERROR, ColorPolicy, require_bt2390
from .share_picture import ORIGINAL
from .share_profiles import frame_rate, share_quality, web_profile

translate = QCoreApplication.translate


def run_process(arguments, cancelled=lambda: False, *, progress_file=None, progress=None):
    if cancelled():
        raise InterruptedError(translate("sharing", "Share canceled"))
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(
            arguments,
            stdout=output,
            stderr=errors,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        try:
            seen = 0
            pending = ""
            def collect_progress():
                nonlocal seen, pending
                if not progress_file or not progress_file.exists():
                    return
                with progress_file.open("r", encoding="utf-8", errors="replace") as status:
                    status.seek(seen)
                    pending += status.read()
                    seen = status.tell()
                lines = pending.split("\n")
                pending = lines.pop()
                for line in lines:
                    if line.startswith("out_time=") and progress:
                        try:
                            hours, minutes, seconds = line[9:].split(":")
                            progress(int(hours) * 3600 + int(minutes) * 60 + float(seconds))
                        except ValueError:
                            pass
            while True:
                if cancelled():
                    raise InterruptedError(translate("sharing", "Share canceled"))
                collect_progress()
                try:
                    process.wait(timeout=0.1)
                    collect_progress()
                    break
                except subprocess.TimeoutExpired:
                    continue
            errors.seek(0)
            if process.returncode:
                raise OSError(
                    errors.read().decode("utf-8", "replace")[-4000:]
                    or translate("sharing", "Media processing failed")
                )
            output.seek(0)
            return output.read()
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


def probe(path, cancelled=lambda: False):
    executable = tool("ffprobe")
    if not executable:
        raise ValueError(translate("sharing", "Share requires ffprobe on PATH"))
    return json.loads(
        run_process(
            [executable, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
            cancelled,
        )
    )


def encode_share(
    clip, destination, stem, selected_range, cancelled, progress, *,
    detailed_progress=None, quality="native", color_policy=None,
    picture_request=None, catalogue=None,
):
    """Create a share; detailed progress uses -1 while output time is unknown."""
    executable = tool("ffmpeg")
    if not executable:
        raise ValueError(translate("sharing", "Share requires ffmpeg on PATH"))
    source = Path(clip["source_path"])
    before = source.stat()
    if detailed_progress:
        detailed_progress(-1, translate("sharing", "Inspecting source…"))
    info = probe(source, cancelled)
    videos = [stream for stream in info["streams"] if stream["codec_type"] == "video"]
    audio = [stream for stream in info["streams"] if stream["codec_type"] == "audio"]
    if not videos:
        raise ValueError(translate("sharing", "Source has no video stream"))
    picture = picture_request.picture if picture_request else None
    choice = picture_request.choice if picture_request else ORIGINAL
    if picture_request and choice is None:
        from .picture_inspection import inspect_picture

        picture = inspect_picture(
            source, catalogue, cancelled, info=info,
            expected_identity=(before.st_size, before.st_mtime_ns),
        )
        choice = picture.initial_choice(picture_request.remember_stretch) if picture else ORIGINAL
    picture_size = picture.output_size(choice, quality) if choice != ORIGINAL else None
    hdr = videos[0].get("color_transfer") in {"smpte2084", "arib-std-b67"}
    color_policy = (color_policy or ColorPolicy()).for_source(source)
    if hdr and color_policy.mapping == "bt2390":
        if detailed_progress:
            detailed_progress(-1, translate("sharing", "Checking HDR processing…"))
        require_bt2390(executable, cancelled)
    web = web_profile(videos[0]) if share_quality(quality) == "web_1080p" else None
    duration = float(info["format"]["duration"])
    start, end = 0.0, duration
    if selected_range:
        if clip["in_ms"] is None or clip["out_ms"] is None:
            raise ValueError(translate("sharing", "A saved valid In/Out range is required"))
        start, end = clip["in_ms"] / 1000, clip["out_ms"] / 1000
        if not 0 <= start < end <= duration + 0.001:
            raise ValueError(translate("sharing", "Saved range is outside the source duration"))
    seeking = selected_range and start > 0
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".dfsorter-share-", dir=destination) as directory:
        temporary = Path(directory) / "share.mp4"
        progress_file = Path(directory) / "ffmpeg-progress.txt"
        filters = []
        origin = float(info["format"].get("start_time", 0))
        for position, stream in enumerate(audio):
            offset = float(stream.get("start_time", origin)) - origin
            # Seeking retains the common source timeline. Resetting each track's
            # first surviving sample would lose its offset relative to the cut.
            timestamps = f"PTS-{start}/TB" if seeking else f"PTS-STARTPTS+{offset}/TB"
            filters.append(
                f"[0:{stream['index']}]asetpts={timestamps},aresample=48000:async=1:first_pts=0,aformat=channel_layouts=stereo[a{position}]"
            )
        if audio:
            inputs = "".join(f"[a{position}]" for position in range(len(audio)))
            audio_start, audio_end = (0, end - start) if seeking else (start, end)
            filters.append(
                f"{inputs}amix=inputs={len(audio)}:duration=longest:dropout_transition=0:normalize=1,apad,atrim=start={audio_start}:end={audio_end},asetpts=PTS-STARTPTS[mixed]"
            )
        reencode = (
            bool(web or picture_size) or selected_range or videos[0]["codec_name"] != "h264" or hdr
        )
        if reencode:
            treatment = color_policy.sdr_filter() + "," if hdr else ""
            timestamps = "" if seeking else "setpts=PTS-STARTPTS,"
            picture_filters = ""
            if picture_size and picture.crop:
                crop = picture.crop
                picture_filters = f"crop={crop.width}:{crop.height}:{crop.x}:{crop.y},"
            size = picture_size or ((web.width, web.height) if web else None)
            if size:
                picture_filters += f"scale={size[0]}:{size[1]}:flags=lanczos,setsar=1,"
            if web and web.fps:
                picture_filters += f"fps={web.fps},"
            filters.append(
                f"[0:{videos[0]['index']}]{timestamps}trim=start={start}:end={end},"
                f"setpts=PTS-STARTPTS,{treatment}{picture_filters}format=yuv420p[video]"
            )
        arguments = [
            executable,
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-y",
        ]
        if seeking:
            # Input seeking decodes only the lead-in from the preceding seek
            # point. Keep source-relative timestamps for exact filter cuts.
            arguments += ["-copyts", "-start_at_zero", "-ss", str(start), "-accurate_seek"]
        if hdr:
            arguments += color_policy.device_arguments()
        arguments += ["-i", str(source)]
        if filters:
            arguments += ["-filter_complex", ";".join(filters)]
        arguments += ["-map", "[video]" if reencode else f"0:{videos[0]['index']}"]
        if audio:
            arguments += ["-map", "[mixed]", "-c:a", "aac", "-b:a", "192k"]
        encoders = [["-c:v", "copy"]]
        if reencode:
            encoders = [
                ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "19", "-b:v", "0"],
                ["-c:v", "libx264", "-preset", "medium", "-crf", "18"],
            ]
        if web:
            rate_control = [
                "-profile:v", "high", "-b:v", f"{web.bitrate}M",
                "-maxrate", f"{web.peak}M", "-bufsize", f"{web.bitrate * 2}M",
            ]
            encoders = [
                ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", *rate_control],
                ["-c:v", "libx264", "-preset", "medium", *rate_control],
            ]
        for attempt, encoder in enumerate(encoders):
            progress(
                translate("sharing", "Sharing {name}: {value} · {value_2:.2f} seconds").format(
                    name=source.name, value=encoder[1], value_2=end - start
                )
            )
            if detailed_progress:
                detailed_progress(
                    -1,
                    translate("sharing", "Retrying with software encoding…")
                    if attempt
                    else translate("sharing", "Starting encoding…"),
                )
            try:
                command = arguments + encoder + (
                    ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]
                    if hdr else []
                ) + [
                        "-fps_mode",
                        "passthrough",
                        "-t",
                        str(end - start),
                        "-movflags",
                        "+faststart",
                        str(temporary),
                    ]
                if detailed_progress:
                    progress_file.unlink(missing_ok=True)
                    command = command[:-1] + ["-progress", str(progress_file), command[-1]]
                    run_process(
                        command,
                        cancelled,
                        progress_file=progress_file,
                        progress=lambda seconds: (
                            detailed_progress(
                                min(88, int(seconds * 88 / max(0.001, end - start))),
                                translate("sharing", "Encoding {name}").format(name=source.name),
                            )
                            if seconds > 0
                            else None
                        ),
                    )
                else:
                    run_process(command, cancelled)
                break
            except InterruptedError:
                raise
            except OSError as error:
                if hdr and color_policy.mapping == "bt2390" and any(
                    marker in str(error).lower()
                    for marker in ("libplacebo", "vulkan", "hwupload", "hwdownload")
                ):
                    raise OSError(f"{BT2390_ERROR}\n{error}") from error
                if attempt == len(encoders) - 1:
                    raise
                logging.warning(
                    "NVIDIA Share encoding unavailable; retrying with x264", exc_info=True
                )
                progress(
                    translate(
                        "sharing", "NVIDIA encoding unavailable; retrying with software encoding"
                    )
                )
        if detailed_progress:
            detailed_progress(90, translate("sharing", "Validating output"))
        result = probe(temporary, cancelled)
        output_video = [stream for stream in result["streams"] if stream["codec_type"] == "video"]
        output_audio = [stream for stream in result["streams"] if stream["codec_type"] == "audio"]
        if (
            not output_video
            or output_video[0]["codec_name"] != "h264"
            or len(output_audio) != bool(audio)
        ):
            raise OSError(translate("sharing", "Share output failed codec/stream validation"))
        output_size = output_video[0]["width"], output_video[0]["height"]
        if picture_size and output_size != picture_size:
            raise OSError(translate("sharing", "Share output failed codec/stream validation"))
        if web and (
            (not picture_size and output_size != (web.width, web.height))
            or output_video[0].get("pix_fmt") != "yuv420p"
            or output_video[0].get("profile") != "High"
            or frame_rate(output_video[0]) > 60
        ):
            raise OSError(translate("sharing", "Share output failed web profile validation"))
        if hdr and any(
            output_video[0].get(field) != "bt709"
            for field in ("color_primaries", "color_transfer", "color_space")
        ):
            raise OSError(translate("sharing", "Share output failed SDR color validation"))
        if hdr and output_video[0].get("color_range") != "tv":
            raise OSError(translate("sharing", "Share output failed SDR range validation"))
        if any(stream["codec_name"] != "aac" or stream["channels"] != 2 for stream in output_audio):
            raise OSError(translate("sharing", "Share output failed audio validation"))
        if abs(float(result["format"]["duration"]) - (end - start)) > 0.15:
            raise OSError(translate("sharing", "Share output failed duration validation"))
        after = source.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise OSError(translate("sharing", "Source changed during sharing"))
        suffix = 0
        total_bytes = temporary.stat().st_size
        while True:
            target = destination / f"{stem}{f' ({suffix})' if suffix else ''}.mp4"
            if target.exists():
                suffix += 1
                continue
            try:
                output = target.open("xb")
            except FileExistsError:
                suffix += 1
                continue
            try:
                with output, temporary.open("rb") as input_file:
                    copied = 0
                    while chunk := input_file.read(1024 * 1024):
                        if cancelled():
                            raise InterruptedError(translate("sharing", "Share canceled"))
                        output.write(chunk)
                        copied += len(chunk)
                        if detailed_progress:
                            detailed_progress(
                                min(99, 95 + int(copied * 4 / max(1, total_bytes))),
                                translate("sharing", "Saving shared clip"),
                            )
                return str(target)
            except BaseException:
                output.close()
                target.unlink(missing_ok=True)
                raise
