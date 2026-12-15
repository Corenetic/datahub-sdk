import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

import yaml

from corenetic.datahub._plugin import (
    ConfigurationError,
    install_codex_skills,
    install_plugin_to,
    resolve_plugin_source,
)


class CommandSkillTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.skills = self.root / ".agents" / "skills"
        self.plugin = resolve_plugin_source()

    def test_cursor_and_codex_parity(self):
        cursor = self.root / "cursor"
        with patch("corenetic.datahub._plugin.CURSOR_USER_MCP", self.root / "mcp.json"):
            install_plugin_to(cursor, host="cursor")
        commands = sorted((self.plugin / "commands").glob("*.md"))
        self.assertTrue(commands)
        for _ in range(2):
            result = install_codex_skills(self.plugin, self.skills)
            self.assertEqual(result["commands"], [p.stem for p in commands])
        for command in commands:
            self.assertEqual((cursor / "commands" / command.name).read_bytes(), command.read_bytes())
            target = self.skills / command.stem
            skill = (target / "SKILL.md").read_text("utf-8")
            self.assertEqual(yaml.safe_load(skill.split("---")[1])["name"], command.stem)
            self.assertNotRegex(skill, r"`/[a-z]+-")
            policy = yaml.safe_load((target / "agents/openai.yaml").read_text("utf-8"))["policy"]
            self.assertIs(policy["allow_implicit_invocation"], False)
        train = self.skills / "generate-train"
        content = (train / "SKILL.md").read_text("utf-8")
        self.assertIn("$validate-train", content)
        for item in ("assets/job-template.yaml", "scripts/draft_job_context.py", "scripts/validate_job.py"):
            ref = "../corenetic-train/" + item
            self.assertIn(ref, content)
            self.assertTrue((train / ref).is_file())

    def test_preserve_foreign_skill(self):
        existing = self.skills / "get-dataset" / "SKILL.md"
        existing.parent.mkdir(parents=True)
        existing.write_text("custom", encoding="utf-8")
        with self.assertRaises(ConfigurationError):
            install_codex_skills(self.plugin, self.skills)
        self.assertEqual(existing.read_text("utf-8"), "custom")
        self.assertFalse((self.skills / "cluster-stats").exists())

