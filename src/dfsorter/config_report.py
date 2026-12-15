"""Machine-readable results from loading the current game definitions."""

import logging
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile


def write_validation_report(registry, directory: Path, path: Path) -> None:
    temporary = None
    try:
        names = sorted(entry.name for entry in directory.glob("*.yaml"))
        filenames = set(names)
        invalid = {}
        general = []
        for error in registry.source_errors:
            filename, _, detail = error.partition(": ")
            if filename in filenames:
                invalid[filename] = " ".join(line.strip() for line in detail.splitlines())
            else:
                general.append(" ".join(line.strip() for line in error.splitlines()))

        count = len(registry.source_errors)
        result = f"{count} problem{'s' if count != 1 else ''}" if count else "no problems"
        lines = [
            "DFSorter game configuration check",
            f"Checked: {datetime.now():%Y-%m-%d %H:%M:%S}",
            f"Folder: {directory}",
            f"Result: {result}",
            "",
            *(f"INVALID  {name}: {invalid[name]}" if name in invalid else f"OK       {name}" for name in names),
            *(f"ERROR    {error}" for error in general),
        ]
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as output:
            temporary = Path(output.name)
            output.write("\n".join(lines) + "\n")
        temporary.replace(path)
        temporary = None
    except OSError as error:
        logging.warning("Could not write the game configuration report: %s", error)
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError as error:
                logging.warning("Could not remove the temporary game configuration report: %s", error)
