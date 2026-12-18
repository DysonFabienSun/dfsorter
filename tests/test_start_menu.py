import os
from pathlib import Path
import pytest
from dfsorter import start_menu

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows shortcuts")

def test_shortcut_roundtrip(tmp_path):
    path=tmp_path/"DFSorter.lnk"; target=tmp_path/"DFSorter.exe"; target.touch()
    start_menu.write_shortcut(path,target,tmp_path,tmp_path/"icon.ico","DFSorter.Desktop")
    assert start_menu.read_target(path).resolve()==target.resolve()

def test_overwrite(tmp_path):
    path=tmp_path/"DFSorter.lnk"; a=tmp_path/"a.exe"; b=tmp_path/"b.exe"; a.touch(); b.touch()
    start_menu.write_shortcut(path,a,tmp_path,tmp_path/"icon.ico","DFSorter.Desktop"); start_menu.write_shortcut(path,b,tmp_path,tmp_path/"icon.ico","DFSorter.Desktop")
    assert start_menu.read_target(path).resolve()==b.resolve()
