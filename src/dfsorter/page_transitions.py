from pathlib import Path

from PySide6.QtCore import QPoint, QTimer
from PySide6.QtGui import QRegion
from PySide6.QtMultimedia import QMediaPlayer

from .color import ColorPolicy
from .playback import playback_start_settings


class PageTransitions:
    def __init__(self, window):
        self.window = window

    def player_loading(self, player):
        window = self.window
        if (
            player.loaded_clip is not None
            and window.current_panel in {"Browse", "Editing", "Export"}
            and player is window.active_player()
        ):
            window.begin_page_transition("clip")

    def player_render_ready(self, player):
        window = self.window
        if (
            window.transition_pending
            and window.current_panel in {"Browse", "Editing", "Export"}
            and player is window.active_player()
        ):
            player.video_container.layout_surface()
            # A native video child can paint above the Qt cover on its first show.
            player.video.setMask(QRegion(0, 0, 1, 1))
            player.video.show()
            window.command_cover.raise_()
            window.transition_cover.raise_()

    def player_ready(self, player):
        window = self.window
        if window.current_panel in {"Browse", "Editing", "Export"} and player is window.active_player():
            window.queue_page_reveal()
        elif player.loaded_clip is not None:
            generation = player.media.generation
            pending = window.pending_page
            if pending is not None and pending["player"] is player:
                QTimer.singleShot(
                    0,
                    lambda: window.finish_pending_navigation(pending["generation"], generation),
                )
            else:
                QTimer.singleShot(0, lambda: window.capture_inactive_frame(player, generation))

    def capture_inactive_frame(self, player, generation):
        window = self.window
        if (
            not player.isVisible()
            and player.media.generation == generation
            and not player.awaiting_frame
            and player.media.mediaStatus() == QMediaPlayer.MediaStatus.LoadedMedia
            and player.prepared_image is None
            and not window.media_info.get(player.loaded_clip["source_path"], {}).get("hdr")
        ):
            image = player.media.frame_image()
            if not image.isNull():
                player.prepared_image = image
                player.prepared_position = player.media.position()

    def position_transition_covers(self):
        window = self.window
        target = window.centralWidget() if window.transition_scope == "page" else window.center
        if window.transition_scope == "clip" and window.current_panel == "Export":
            target = window.export_player.video_container
        window.transition_cover.setGeometry(
            target.mapTo(window.centralWidget(), QPoint(0, 0)).x(),
            target.mapTo(window.centralWidget(), QPoint(0, 0)).y(),
            target.width(),
            target.height(),
        )
        window.command_cover.setGeometry(window.command_area.rect())
        window.transition_image.setGeometry(window.transition_cover.rect())

    def begin_page_transition(self, scope="page"):
        window = self.window
        window.cancel_prepared_video_reveal()
        if window.current_panel == "Browse":
            window.thumbnails.pause()
        active = window.active_player() if window.current_panel in {"Browse", "Editing", "Export"} else None
        active_hdr = bool(
            active and active.loaded_clip and window.media_info.get(
                active.loaded_clip["source_path"], {}
            ).get("hdr")
        )
        if scope == "page" and not window.transition_pending and window.isVisible() and not active_hdr:
            window.transition_image.setPixmap(window.centralWidget().grab())
            window.transition_image.show()
            window.transition_image.raise_()
            window.loading_label.raise_()
        else:
            window.transition_image.hide()
            window.transition_image.clear()
        if not window.transition_pending or scope == "page":
            window.transition_scope = scope
        window.transition_generation += 1
        if not window.transition_pending:
            window.transition_pending = True
            window.loading_label.hide()
            window.loading_indicator_timer.start()
        for player in (window.player, window.export_player, window.browse.player):
            policy = player.video.sizePolicy()
            policy.setRetainSizeWhenHidden(True)
            player.video.setSizePolicy(policy)
            player.video.hide()
            player.video.clearMask()
        window.position_transition_covers()
        window.command_cover.setVisible(
            window.transition_scope == "clip" and window.current_panel == "Editing"
        )
        window.command_cover.raise_()
        window.transition_cover.show()
        window.transition_cover.raise_()

    def queue_page_reveal(self):
        window = self.window
        generation = window.transition_generation
        QTimer.singleShot(0, lambda: window.reveal_page(generation))

    def reveal_page(self, generation):
        window = self.window
        if generation != window.transition_generation or not window.transition_pending:
            return
        if (
            window.current_panel in {"Browse", "Editing", "Export"}
            and window.active_player().awaiting_frame
        ):
            return
        window.loading_indicator_timer.stop()
        window.transition_pending = False
        window.centralWidget().layout().activate()
        for player in (window.player, window.export_player, window.browse.player):
            player.video_container.layout_surface()
            player.video.clearMask()
            player.video.show()
        window.transition_cover.hide()
        window.command_cover.hide()
        window.transition_image.hide()
        window.transition_image.clear()
        window.resume_thumbnails()

    def cancel_page_transition(self):
        window = self.window
        if not window.transition_pending:
            return
        window.transition_generation += 1
        window.transition_pending = False
        window.loading_indicator_timer.stop()
        window.transition_cover.hide()
        window.command_cover.hide()
        window.transition_image.hide()
        window.transition_image.clear()
        for player in (window.player, window.export_player, window.browse.player):
            player.video.clearMask()
            player.video.show()
        window.resume_thumbnails()

    def page_needs_cover(self, name, clip=None):
        window = self.window
        if name not in {"Browse", "Editing", "Export"}:
            return False
        if name == window.current_panel:
            return True
        if name == "Export":
            clip = clip if clip is not None else window.expected_export_clip()
            player = window.export_player
            return clip is not None and not window.player_has_clip(player, clip)
        if name == "Browse":
            clip = clip if clip is not None else window.expected_browse_clip()
            player = window.browse.player
        else:
            clip = clip if clip is not None else window.expected_editing_clip()
            player = window.player
        if clip is None:
            return False
        return not window.player_has_clip(player, clip)

    def cancel_prepared_video_reveal(self):
        window = self.window
        window.prepared_reveal_generation += 1
        for player in (window.player, window.export_player, window.browse.player):
            if not player.video_container.prepared_frame.isHidden():
                player.video.hide()
                player.video_container.clear_prepared_frame()
                player.video.clearMask()

    def prepared_video_is_current(self, panel, player, media_generation, reveal_generation):
        window = self.window
        return (
            window.current_panel == panel
            and not window.transition_pending
            and player.media.generation == media_generation
            and window.prepared_reveal_generation == reveal_generation
        )

    def show_ready_video(self, panel, player, media_generation, reveal_generation):
        window = self.window
        if not window.prepared_video_is_current(
            panel, player, media_generation, reveal_generation
        ):
            return
        window.centralWidget().layout().activate()
        player.video_container.layout_surface()
        player.video.setMask(QRegion(0, 0, 1, 1))
        player.video.show()
        player.video_container.prepared_frame.raise_()
        geometry = (player.video.size(), player.video.devicePixelRatioF())
        screen = player.video.screen()
        refresh_rate = screen.refreshRate() if screen else 60
        frame_delay = max(1, round(2000 / refresh_rate)) if refresh_rate > 0 else 33
        delay = max(100, frame_delay) if player.warmed_video_geometry != geometry else frame_delay
        window.prepared_reveal_attempt += 1
        attempt = window.prepared_reveal_attempt
        QTimer.singleShot(
            delay,
            lambda: window.finish_ready_video(
                panel, player, media_generation, reveal_generation, attempt, geometry
            ),
        )

    def finish_ready_video(
        self, panel, player, media_generation, reveal_generation, attempt, geometry
    ):
        window = self.window
        if (
            attempt != window.prepared_reveal_attempt
            or not window.prepared_video_is_current(
                panel, player, media_generation, reveal_generation
            )
        ):
            return
        if (player.video.size(), player.video.devicePixelRatioF()) != geometry:
            window.show_ready_video(panel, player, media_generation, reveal_generation)
            return
        player.video.clearMask()
        player.video_container.clear_prepared_frame()
        player.native_surface_warmed = True
        player.warmed_video_geometry = geometry

    def prepare_ready_player(self, name, target_clip, needs_cover):
        window = self.window
        ready_player = None
        if not needs_cover and name != window.current_panel:
            if name == "Browse" and target_clip is not None:
                ready_player = window.browse.player
            elif name == "Editing" and target_clip is not None:
                ready_player = window.player
            elif name == "Export" and target_clip is not None:
                ready_player = window.export_player
            if (
                ready_player is not None
                and ready_player.media.mediaStatus() != QMediaPlayer.MediaStatus.LoadedMedia
            ):
                ready_player = None
        if ready_player is not None:
            policy = ready_player.video.sizePolicy()
            policy.setRetainSizeWhenHidden(True)
            ready_player.video.setSizePolicy(policy)
            ready_player.video.hide()
        return ready_player

    def reveal_ready_player(self, name, ready_player):
        window = self.window
        if ready_player is not None and not window.transition_pending:
            ready_player.video_container.layout_surface()
            if not window.media_info.get(ready_player.loaded_clip["source_path"], {}).get("hdr"):
                image = ready_player.prepared_image
                if image is None:
                    image = ready_player.media.frame_image()
                ready_player.video_container.show_prepared_frame(image)
            # The splitter can resize the new page on the next event pass.
            QTimer.singleShot(
                0,
                lambda panel=name, player=ready_player,
                media_generation=ready_player.media.generation,
                reveal_generation=window.prepared_reveal_generation:
                    window.show_ready_video(panel, player, media_generation, reveal_generation),
            )

    def player_has_clip(self, player, clip):
        window = self.window
        return (
            clip is not None
            and player.loaded_clip is not None
            and getattr(player, "loaded_start_settings", None)
            == playback_start_settings(window.settings, player.pane)
            and getattr(player, "loaded_color_policy", None)
            == ColorPolicy.from_settings(window.settings).for_source(clip["source_path"])
            and window.clip_load_key(player.loaded_clip, player.pane)
            == window.clip_load_key(clip, player.pane)
            and not player.awaiting_frame
        )

    def clip_load_key(self, clip, pane="Editing"):
        window = self.window
        if clip is None:
            return None
        source = Path(clip["source_path"])
        try:
            stamp = window.source_stat(str(source))
            if stamp is None:
                raise OSError
            identity = (stamp.st_size, stamp.st_mtime_ns)
        except OSError:
            identity = None
        return (
            clip["clip_id"], clip["source_path"], identity,
            clip["in_ms"], clip["out_ms"],
            playback_start_settings(window.settings, pane),
            ColorPolicy.from_settings(window.settings).for_source(clip["source_path"]),
        )

    def refresh_video_preferences(self):
        window = self.window
        window.prepared_clips.clear()
        for player in (window.player, window.browse.player, window.export_player):
            player.refresh_color_policy()
        window.browse.update_share()
        window.thumbnail_timer.start()
        window.schedule_preload()

    def schedule_preload(self):
        window = self.window
        if not window.close_requested and hasattr(window, "preload_timer"):
            window.preload_timer.start()

    def prepare_inactive_clips(self):
        window = self.window
        if window.close_requested:
            return
        for player in (window.player, window.browse.player, window.export_player):
            if player.loaded_clip is not None:
                window.source_stats.pop(player.loaded_clip["source_path"], None)
        for panel, player, clip in (
            ("Browse", window.browse.player, window.expected_browse_clip()),
            ("Editing", window.player, window.expected_editing_clip()),
            ("Export", window.export_player, window.expected_export_clip()),
        ):
            if window.current_panel == panel:
                continue
            key = window.clip_load_key(clip, panel)
            if panel in window.prepared_clips and window.prepared_clips[panel] == key:
                continue
            window.prepared_clips[panel] = key
            if clip is not None and window.player_has_clip(player, clip):
                continue
            if clip is not None or player.loaded_clip is not None:
                player.load(clip)

    def take_prepared_clip(self, panel, clip):
        window = self.window
        key = window.prepared_clips.pop(panel, None)
        return key is not None and key == window.clip_load_key(clip, panel)
