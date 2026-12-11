from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "plugin" / "corenetic-datahub"
PLUGIN_FIELDS = {
    "$schema",
    "name",
    "version",
    "description",
    "author",
    "homepage",
    "repository",
    "license",
    "keywords",
    "extensions",
}
REQUIRED_COMMANDS = {
    "dh-whoami.md",
    "list-datasets.md",
    "get-dataset.md",
    "list-dataset-metas.md",
    "list-models.md",
    "get-model.md",
    "list-model-versions.md",
    "list-model-artifacts.md",
    "list-train-jobs.md",
    "train-status.md",
    "validate-train.md",
    "submit-train.md",
    "train-logs.md",
    "cluster-stats.md",
    "stop-train.md",
    "destroy-train.md",
}


def test_agent_plugin_manifest_is_closed_and_mcp_declares_stdio():
    manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    assert manifest["$schema"] == "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
    assert set(manifest) <= PLUGIN_FIELDS
    assert "displayName" not in manifest
    mcp = json.loads((ROOT / "mcp.json").read_text(encoding="utf-8"))
    assert mcp["$schema"] == "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json"
    server = mcp["mcpServers"]["corenetic-datahub"]
    assert server["type"] == "stdio"
    assert server["command"] == "corenetic-mcp"
    assert " " not in server["command"]


def test_cursor_manifest_points_at_commands_skills_and_mcp():
    cursor = json.loads((ROOT / ".cursor-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert cursor["name"] == "corenetic-datahub"
    assert cursor["skills"] == "./skills"
    assert cursor["commands"] == "./commands"
    assert cursor["mcpServers"] == "./mcp.json"


def test_skills_have_required_sections_and_sidecars():
    for skill in (ROOT / "skills").iterdir():
        text = (skill / "SKILL.md").read_text(encoding="utf-8")
        assert "## When to use" in text
        assert "## Instructions" in text
        assert "auth_status" in text
        assert (skill / "references").is_dir()
        assert (skill / "assets").is_dir()
        assert (skill / "scripts").is_dir()
        assert (skill / "references" / "tools.md").is_file()
    commands = {path.name for path in (ROOT / "commands").glob("*.md")}
    assert commands >= REQUIRED_COMMANDS
    assert (ROOT / "README.md").is_file()


def test_train_template_validates_locally():
    script = ROOT / "skills" / "corenetic-train" / "scripts" / "validate_job.py"
    template = ROOT / "skills" / "corenetic-train" / "assets" / "job-template.yaml"
    completed = subprocess.run(
        [sys.executable, str(script), str(template)],
        check=False,
        text=True,
        capture_output=True,
    )
    assert completed.returncode == 0, completed.stderr
    assert json.loads(completed.stdout)["ok"] is True
