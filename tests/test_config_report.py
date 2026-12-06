from dfsorter.config import Registry
from dfsorter.config_report import write_validation_report


def write_game(directory, name, code):
    path = directory / f"{name}.yaml"
    path.write_text(f"name: {name}\ncode: {code}\nfields: {{}}\ndisplay_order: [mainline]\n", encoding="utf-8")
    return path


def test_clean_report_lists_files_in_order(tmp_path):
    directory = tmp_path / "games"
    directory.mkdir()
    write_game(directory, "Zulu", "ZUL")
    write_game(directory, "Alpha", "ALP")
    report = tmp_path / "validation-report.txt"
    write_validation_report(Registry(directory), directory, report)
    lines = report.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "DFSorter game configuration check"
    assert lines[1].startswith("Checked: ")
    assert lines[2:5] == [f"Folder: {directory}", "Result: no problems", ""]
    assert lines[5:] == ["OK       Alpha.yaml", "OK       Zulu.yaml"]


def test_invalid_report_replaces_previous_results_on_one_line(tmp_path):
    directory = tmp_path / "games"
    directory.mkdir()
    invalid = write_game(directory, "Alpha", "ALP")
    write_game(directory, "Zulu", "ZUL")
    report = tmp_path / "validation-report.txt"
    write_validation_report(Registry(directory), directory, report)
    invalid.write_text("name: [\n", encoding="utf-8")
    write_validation_report(Registry(directory), directory, report)
    lines = report.read_text(encoding="utf-8").splitlines()
    assert lines[3] == "Result: 1 problem"
    assert len(lines[5:]) == 2
    assert lines[5].startswith("INVALID  Alpha.yaml: ")
    assert lines[6] == "OK       Zulu.yaml"


def test_empty_report_lists_registry_error(tmp_path):
    directory = tmp_path / "games"
    report = tmp_path / "validation-report.txt"
    write_validation_report(Registry(directory), directory, report)
    lines = report.read_text(encoding="utf-8").splitlines()
    assert lines[3] == "Result: 1 problem"
    assert lines[5:] == [f"ERROR    No game YAML files found in {directory}"]
