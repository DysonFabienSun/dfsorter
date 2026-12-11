"""File operations shared by atomic writes and export publishing."""

import logging
import os
from time import sleep


logger = logging.getLogger(__name__)


def replace_with_retry(source, target, *, attempts=10, delay=0.1, operation=os.replace):
    """Retry a replacement when access to either path is temporarily denied."""
    for attempt in range(1, attempts):
        try:
            return operation(source, target)
        except PermissionError:
            logger.debug("Retrying replacement of %s with %s (attempt %d of %d)",
                         target, source, attempt + 1, attempts)
            sleep(delay)
    return operation(source, target)
