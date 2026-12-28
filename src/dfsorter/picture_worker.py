"""Keep one Share picture inspection active and retain only the latest queued request."""

import logging
from concurrent.futures import ThreadPoolExecutor
from threading import Event

from PySide6.QtCore import QObject, Qt, Signal

from .picture_inspection import inspect_picture


class PictureWorker(QObject):
    ready = Signal(object, object)
    finished = Signal(object, object)

    def __init__(self, catalogue, parent=None):
        super().__init__(parent)
        self.catalogue = catalogue
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="share-picture")
        self.stopped = Event()
        self.running = None
        self.queued = None
        self.finished.connect(self._finished, Qt.ConnectionType.QueuedConnection)

    def request(self, ticket, path):
        self.queued = (ticket, path)
        self._dispatch()

    def discard(self, ticket):
        if self.queued and self.queued[0] is ticket:
            self.queued = None

    def _dispatch(self):
        if self.stopped.is_set() or self.running is not None or self.queued is None:
            return
        ticket, path = self.queued
        self.queued = None
        self.running = self.executor.submit(inspect_picture, path, self.catalogue, self.stopped.is_set)

        def complete(future):
            try:
                picture = future.result()
            except InterruptedError:
                picture = None
            except Exception:
                logging.exception("Share picture inspection failed for %s", path)
                picture = None
            if not self.stopped.is_set():
                self.finished.emit(ticket, picture)

        self.running.add_done_callback(complete)

    def _finished(self, ticket, picture):
        self.running = None
        if not self.stopped.is_set():
            self.ready.emit(ticket, picture)
            self._dispatch()

    def close(self):
        self.stopped.set()
        self.queued = None
        self.executor.shutdown(wait=True, cancel_futures=True)
