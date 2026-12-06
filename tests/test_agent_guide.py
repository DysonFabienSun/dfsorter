import re

import yaml

from dfsorter.app_paths import agent_guide_path, install_agent_guide
from dfsorter.config import Registry


def test_complete_examples_load_as_game_configs(tmp_path):
    text = agent_guide_path().read_text(encoding="utf-8")
    examples = re.findall(r"^```yaml\n# example: complete game\n(.*?)^```", text, re.M | re.S)
    assert examples
    for example in examples:
        path = tmp_path / "Example.yaml"
        path.write_text(example, encoding="utf-8")
        registry = Registry(tmp_path)
        assert not registry.errors, registry.errors
        assert registry.game(yaml.safe_load(example)["name"]) is not None


def test_agent_guide_frontmatter():
    text = agent_guide_path().read_text(encoding="utf-8")
    first, frontmatter, _ = text.split("---\n", 2)
    assert not first
    metadata = yaml.safe_load(frontmatter)
    assert metadata["name"] == agent_guide_path().parent.name
    assert metadata["description"]


def test_install_agent_guide_overwrites_existing_copy(tmp_path):
    source = agent_guide_path().parent.parent
    target = tmp_path / "configs/agent-skill"
    installed = target / agent_guide_path().relative_to(source)
    installed.parent.mkdir(parents=True)
    installed.write_text("old content", encoding="utf-8")
    install_agent_guide(source, target)
    assert installed.read_bytes() == agent_guide_path().read_bytes()
