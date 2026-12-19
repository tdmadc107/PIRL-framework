"""Run the installer (bin/pirl.mjs) against temporary workspaces: install, adapters, removal and update with merges."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
# An installed copy has no package.json: the installer is tested in the source repository only.
PACKAGE = json.loads((REPO / "package.json").read_text(encoding="utf-8")) if (REPO / "package.json").is_file() else None
HOST_FILES = {
    "claude": (".claude/rules/pirl.md", ".claude/skills"),
    "copilot": (".github/instructions/pirl.instructions.md", ".github/skills"),
    "codex": ("AGENTS.md", ".agents/skills"),
    "cursor": (".cursor/rules/pirl.mdc", ".cursor/skills"),
    "gemini": ("GEMINI.md", ".gemini/skills"),
    "antigravity": (".agents/rules/pirl.md", ".agents/skills"),
}
# The project-level file where each host reads MCP servers, and the key that holds them.
MCP_FILES = {
    "claude": (".mcp.json", "mcpServers"),
    "gemini": (".gemini/settings.json", "mcpServers"),
    "cursor": (".cursor/mcp.json", "mcpServers"),
    "codex": (".codex/config.toml", "mcp_servers"),
    "antigravity": (".agents/mcp_config.json", "mcpServers"),
}


def make_package(destination: Path, version: str | None = None) -> Path:
    """A copy of what npm would publish: package.json, LICENSE, README.md and the `files` list, without local outputs."""

    destination.mkdir(parents=True)
    for rel in ("LICENSE", "README.md"):
        shutil.copy(REPO / rel, destination / rel)
    for entry in PACKAGE["files"]:
        if entry.endswith("/"):
            shutil.copytree(REPO / entry, destination / entry, ignore=shutil.ignore_patterns("__pycache__", "records"))
        elif "*" in entry:
            for source in REPO.glob(entry):
                (destination / entry).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(source, destination / source.relative_to(REPO))
        else:
            (destination / entry).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / entry, destination / entry)
    (destination / "package.json").write_text(json.dumps(dict(PACKAGE, version=version or PACKAGE["version"])), encoding="utf-8")
    return destination


@unittest.skipUnless(PACKAGE and shutil.which("node") and shutil.which("git"), "the package source, node and git are required")
class InstallerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.temp = Path(temporary.name)
        self.package = make_package(self.temp / "package-a")
        self.ws = self.temp / "workspace"
        self.ws.mkdir()
        subprocess.run(["git", "-C", str(self.ws), "init", "-q"], check=True)
        (self.ws / "AGENTS.md").write_text("# Shop\n\nRun the tests with `make test`.\n", encoding="utf-8")

    def run_cli(self, *args, package=None, cwd=None):
        script = (package or self.package) / "bin/pirl.mjs"
        result = subprocess.run(["node", str(script), *args], cwd=cwd or self.ws, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, encoding="utf-8")
        return result.returncode, result.stdout + result.stderr

    def manifest(self):
        return json.loads((self.ws / ".pirl/manifest.json").read_text(encoding="utf-8"))

    def test_install_creates_each_host_adapter_and_keeps_private_outputs_out_of_git(self):
        code, out = self.run_cli("init", "--host", ",".join(HOST_FILES))
        self.assertEqual(code, 0, out)
        skills = sorted(p.name for p in (self.ws / ".pirl/.skills").iterdir())
        agents = (self.ws / ".pirl/AGENTS.md").read_text(encoding="utf-8").strip()
        for host, (instructions, skill_dir) in HOST_FILES.items():
            with self.subTest(host=host):
                text = (self.ws / instructions).read_text(encoding="utf-8")
                if host == "codex":
                    # This host caps the size of its instruction files, so its block only points to the Hub.
                    self.assertIn("read `.pirl/AGENTS.md`", text)
                    self.assertNotIn(agents, text)
                elif host == "antigravity":
                    # This host caps the size of each rule file below the full text, so its rule holds the Hub's AGENTS.md alone.
                    self.assertTrue(text.startswith("---\ntrigger: always_on\n---\n"))
                    self.assertIn(agents, text)
                    self.assertNotIn((self.ws / ".pirl/CONTEXT.md").read_text(encoding="utf-8").strip(), text)
                else:
                    self.assertIn(agents, text)
                    self.assertIn((self.ws / ".pirl/CONTEXT.md").read_text(encoding="utf-8").strip(), text)
                self.assertEqual(sorted(p.name for p in (self.ws / skill_dir).iterdir()), skills)
                for skill in skills:
                    self.assertIn(f".pirl/.skills/{skill}/SKILL.md", (self.ws / skill_dir / skill / "SKILL.md").read_text(encoding="utf-8"))
        # The user's own AGENTS.md keeps its content; the PIRL part is a marked block after it.
        self.assertTrue((self.ws / "AGENTS.md").read_text(encoding="utf-8").startswith("# Shop\n\nRun the tests with `make test`.\n\n<!-- pirl:begin -->"))
        self.assertEqual(self.run_cli("check")[0], 0)
        self.assertEqual(self.run_cli("check", cwd=self.temp, package=self.ws / ".pirl")[0], 0)
        files = set(self.manifest()["files"])
        self.assertFalse([f for f in files if "records/" in f or "__pycache__" in f])
        self.assertIn(".gitignore", files)
        for private in (".pirl/order-email_20261028-101010/01-plan.md", ".pirl/.agents/evals/records/plan/2026-10-28.jsonl", ".pirl/.tmp/x"):
            with self.subTest(private=private):
                self.assertEqual(subprocess.run(["git", "-C", str(self.ws), "check-ignore", "-q", "--no-index", private]).returncode, 0)

    def test_each_host_runs_a_skill_only_when_the_user_invokes_it(self):
        self.assertEqual(self.run_cli("init", "--host", ",".join(HOST_FILES))[0], 0)
        skills = sorted(p.name for p in (self.ws / ".pirl/.skills").iterdir())
        for host, (_, skill_dir) in HOST_FILES.items():
            for skill in skills:
                with self.subTest(host=host, skill=skill):
                    text = (self.ws / skill_dir / skill / "SKILL.md").read_text(encoding="utf-8")
                    self.assertIn("when the host selected it on its own, do not follow it", text)
                    frontmatter = text.split("---")[1]
                    self.assertEqual("disable-model-invocation: true" in frontmatter, host in ("claude", "copilot", "cursor"))
        for skill in skills:
            with self.subTest(skill=skill):
                policy = (self.ws / ".agents/skills" / skill / "agents/openai.yaml").read_text(encoding="utf-8")
                self.assertIn("allow_implicit_invocation: false", policy)
                command = (self.ws / ".gemini/commands" / f"{skill}.toml").read_text(encoding="utf-8")
                self.assertIn(f".pirl/.skills/{skill}/SKILL.md", command)
                self.assertIn("{{args}}", command)
        self.assertEqual(self.run_cli("remove", "--host", "gemini,codex")[0], 0)
        self.assertFalse((self.ws / ".gemini/commands").exists())
        self.assertFalse((self.ws / ".agents/skills/pirl-plan/agents").exists())
        self.assertTrue((self.ws / ".agents/skills/pirl-plan/SKILL.md").is_file())

    def test_size_capped_host_gets_the_rules_alone_until_the_file_holds_the_users_content(self):
        (self.ws / "AGENTS.md").unlink()
        self.assertEqual(self.run_cli("init", "--host", "codex")[0], 0)
        agents = (self.ws / ".pirl/AGENTS.md").read_text(encoding="utf-8").strip()
        context = (self.ws / ".pirl/CONTEXT.md").read_text(encoding="utf-8").strip()
        text = (self.ws / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn(agents, text)
        self.assertNotIn(context, text)
        (self.ws / "AGENTS.md").write_text("# Shop\n\n" + text, encoding="utf-8")
        self.assertNotEqual(self.run_cli("check")[0], 0)
        self.assertEqual(self.run_cli("sync")[0], 0)
        text = (self.ws / "AGENTS.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# Shop\n"))
        self.assertIn("read `.pirl/AGENTS.md`", text)
        self.assertNotIn(agents, text)
        self.assertEqual(self.run_cli("remove", "--host", "codex")[0], 0)
        self.assertEqual((self.ws / "AGENTS.md").read_text(encoding="utf-8"), "# Shop\n")

    def test_size_capped_rule_file_points_to_the_rules_once_they_no_longer_fit(self):
        agents = self.package / "AGENTS.md"
        agents.write_text(agents.read_text(encoding="utf-8") + "\nA longer rule.\n" * 2000, encoding="utf-8")
        self.assertEqual(self.run_cli("init", "--host", "antigravity")[0], 0)
        text = (self.ws / ".agents/rules/pirl.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\ntrigger: always_on\n---\n"))
        self.assertIn("read `.pirl/AGENTS.md`", text)
        self.assertNotIn("A longer rule.", text)

    def test_hosts_that_share_a_skill_folder_keep_it_until_the_last_one_is_removed(self):
        self.assertEqual(self.run_cli("init", "--host", "codex,antigravity")[0], 0)
        self.assertEqual(self.run_cli("remove", "--host", "codex")[0], 0)
        self.assertTrue((self.ws / ".agents/skills/pirl-plan/SKILL.md").is_file())
        self.assertTrue((self.ws / ".agents/rules/pirl.md").is_file())
        self.assertEqual(self.run_cli("check")[0], 0)
        self.assertEqual(self.run_cli("remove", "--host", "antigravity")[0], 0)
        self.assertFalse((self.ws / ".agents").exists())

    def test_each_adapter_file_keeps_one_line_ending(self):
        (self.ws / "AGENTS.md").write_bytes(b"# Shop\r\n\r\nRun the tests with `make test`.\r\n")
        self.assertEqual(self.run_cli("init", "--host", ",".join(HOST_FILES))[0], 0)
        # A file the installer creates uses LF; the block in the user's own file takes that file's CRLF.
        created = [p for p in self.ws.rglob("*") if p.is_file() and not {".pirl", ".git"} & set(p.relative_to(self.ws).parts)]
        for file in created:
            if file.name != "AGENTS.md":
                with self.subTest(file=file):
                    self.assertNotIn(b"\r", file.read_bytes())
        agents = (self.ws / "AGENTS.md").read_bytes()
        self.assertTrue(agents.startswith(b"# Shop\r\n\r\nRun the tests with `make test`.\r\n\r\n<!-- pirl:begin -->\r\n"))
        self.assertEqual(agents.count(b"\n"), agents.count(b"\r\n"))
        # A checkout that turned an adapter into CRLF is up to date; one that mixes line endings is rewritten in the one it mostly uses.
        rule = self.ws / ".claude/rules/pirl.md"
        lines = rule.read_bytes().split(b"\n")
        rule.write_bytes(b"\r\n".join(lines))
        self.assertEqual(self.run_cli("check")[0], 0)
        rule.write_bytes(b"\n".join(lines[:5]) + b"\n" + b"\r\n".join(lines[5:]))
        self.assertNotEqual(self.run_cli("check")[0], 0)
        self.assertEqual(self.run_cli("sync")[0], 0)
        data = rule.read_bytes()
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))
        self.assertEqual(self.run_cli("check")[0], 0)

    def test_install_restores_the_gitignore_that_npm_renames(self):
        # npm unpacks a published .gitignore as .npmignore; the Hub still needs it as .gitignore.
        (self.package / ".gitignore").rename(self.package / ".npmignore")
        code, out = self.run_cli("init", "--host", "claude")
        self.assertEqual(code, 0, out)
        self.assertTrue((self.ws / ".pirl/.gitignore").is_file())
        self.assertFalse((self.ws / ".pirl/.npmignore").exists())

    def test_install_refuses_what_it_did_not_create_and_leaves_nothing(self):
        own = self.ws / ".claude/skills/pirl-plan/SKILL.md"
        own.parent.mkdir(parents=True)
        own.write_text("my own skill\n", encoding="utf-8")
        code, out = self.run_cli("init", "--host", "claude")
        self.assertNotEqual(code, 0)
        self.assertIn("not created by", out)
        self.assertEqual(own.read_text(encoding="utf-8"), "my own skill\n")
        self.assertFalse((self.ws / ".pirl").exists())
        self.assertFalse((self.ws / ".claude/rules").exists())

    def test_without_a_terminal_hosts_must_be_named_and_the_folder_must_be_the_repository_root(self):
        code, out = self.run_cli("init")
        self.assertNotEqual(code, 0)
        self.assertIn("--host is required", out)
        (self.ws / "packages/web").mkdir(parents=True)
        code, out = self.run_cli("init", "--host", "claude", cwd=self.ws / "packages/web")
        self.assertNotEqual(code, 0)
        self.assertIn("not its root", out)
        self.assertFalse((self.ws / "packages/web/.pirl").exists())

    def test_sync_follows_framework_edits_and_protects_hand_edits(self):
        self.assertEqual(self.run_cli("init", "--host", "claude")[0], 0)
        with (self.ws / ".pirl/AGENTS.md").open("a", encoding="utf-8") as handle:
            handle.write("\nAn improvement.\n")
        self.assertNotEqual(self.run_cli("check")[0], 0)
        self.assertEqual(self.run_cli("sync")[0], 0)
        self.assertIn("An improvement.", (self.ws / ".claude/rules/pirl.md").read_text(encoding="utf-8"))
        self.assertEqual(self.run_cli("check")[0], 0)
        rule = self.ws / ".claude/rules/pirl.md"
        rule.write_text("edited by hand\n", encoding="utf-8")
        with (self.ws / ".pirl/AGENTS.md").open("a", encoding="utf-8") as handle:
            handle.write("\nAnother improvement.\n")
        code, out = self.run_cli("sync")
        self.assertNotEqual(code, 0)
        self.assertIn("edited by hand", out)
        # check points to the command that resolves it, since a plain sync refuses.
        code, out = self.run_cli("check")
        self.assertNotEqual(code, 0)
        self.assertIn("sync --force", out)
        self.assertEqual(rule.read_text(encoding="utf-8"), "edited by hand\n")
        self.assertEqual(self.run_cli("sync", "--force")[0], 0)
        self.assertIn("Another improvement.", rule.read_text(encoding="utf-8"))

    def test_remove_deletes_only_what_the_host_got(self):
        self.assertEqual(self.run_cli("init", "--host", "codex,gemini,claude")[0], 0)
        self.assertEqual(self.run_cli("remove", "--host", "codex,gemini")[0], 0)
        self.assertEqual((self.ws / "AGENTS.md").read_text(encoding="utf-8"), "# Shop\n\nRun the tests with `make test`.\n")
        self.assertFalse((self.ws / "GEMINI.md").exists())
        self.assertFalse((self.ws / ".agents").exists())
        self.assertFalse((self.ws / ".gemini").exists())
        self.assertTrue((self.ws / ".claude/rules/pirl.md").is_file())
        self.assertEqual(self.manifest()["hosts"], ["claude"])
        self.assertTrue((self.ws / ".pirl/AGENTS.md").is_file())

    def server(self, rel, key="mcpServers"):
        text = (self.ws / rel).read_text(encoding="utf-8")
        return (tomllib.loads(text) if rel.endswith(".toml") else json.loads(text))[key]

    def test_new_install_registers_the_browser_mcp_server_where_each_host_reads_it(self):
        code, out = self.run_cli("init", "--host", ",".join(HOST_FILES))
        self.assertEqual(code, 0, out)
        for host, (rel, key) in MCP_FILES.items():
            with self.subTest(host=host):
                entry = self.server(rel, key)["playwright"]
                self.assertEqual((entry["command"], entry["args"]), ("node", [".pirl/bin/pirl.mjs", "mcp"]))
                self.assertEqual(entry.get("type"), "stdio" if host == "cursor" else None)
                self.assertEqual(entry.get("startup_timeout_sec"), 60 if host == "codex" else None)
        # A host with no project-level MCP file is told how to register the server by hand.
        self.assertIn("GitHub Copilot has no project-level MCP file", out)
        self.assertNotIn("Codex CLI has no project-level MCP file", out)
        self.assertTrue(self.manifest()["mcp"])
        self.assertEqual(sorted(self.manifest()["mcpFiles"]), sorted(rel for rel, _ in MCP_FILES.values()))
        self.assertEqual(self.run_cli("check")[0], 0)

    def test_the_setting_follows_the_flags_and_an_existing_install_keeps_its_own(self):
        self.assertEqual(self.run_cli("init", "--host", "claude", "--no-mcp")[0], 0)
        self.assertFalse((self.ws / ".mcp.json").exists())
        self.assertNotIn("mcp", self.manifest())
        # A plain sync keeps the setting; --mcp registers the server, --no-mcp removes what was created.
        self.assertEqual(self.run_cli("sync")[0], 0)
        self.assertFalse((self.ws / ".mcp.json").exists())
        self.assertEqual(self.run_cli("sync", "--mcp")[0], 0)
        self.assertIn("playwright", self.server(".mcp.json"))
        self.assertEqual(self.run_cli("sync")[0], 0)
        self.assertTrue((self.ws / ".mcp.json").is_file())
        self.assertEqual(self.run_cli("sync", "--no-mcp")[0], 0)
        self.assertFalse((self.ws / ".mcp.json").exists())
        self.assertNotIn("mcpFiles", self.manifest())

    def test_an_mcp_file_the_user_owns_or_edited_is_never_overwritten_and_never_stops_the_adapters(self):
        own = self.ws / ".mcp.json"
        own.write_text(json.dumps({"mcpServers": {"other": {"command": "x"}}}), encoding="utf-8")
        code, out = self.run_cli("init", "--host", "claude,gemini")
        self.assertEqual(code, 0, out)
        self.assertIn(".mcp.json: exists and was not created by", out)
        self.assertEqual(list(self.server(".mcp.json")), ["other"])
        self.assertNotIn(".mcp.json", self.manifest()["mcpFiles"])
        # A file PIRL created and the user then edited is released, with a note, and survives host removal.
        created = self.ws / ".gemini/settings.json"
        data = json.loads(created.read_text(encoding="utf-8"))
        data["mcpServers"]["mine"] = {"command": "y"}
        created.write_text(json.dumps(data), encoding="utf-8")
        code, out = self.run_cli("sync")
        self.assertEqual(code, 0, out)
        self.assertIn(".gemini/settings.json: edited by hand", out)
        self.assertEqual(sorted(self.server(".gemini/settings.json")), ["mine", "playwright"])
        self.assertEqual(self.manifest().get("mcpFiles", {}), {})
        self.assertEqual(self.run_cli("remove", "--host", "gemini")[0], 0)
        self.assertTrue(created.is_file())

    def test_a_server_the_user_already_registered_needs_no_note(self):
        (self.ws / ".mcp.json").write_text(json.dumps({"mcpServers": {"playwright": {"command": "mine"}}}), encoding="utf-8")
        code, out = self.run_cli("init", "--host", "claude")
        self.assertEqual(code, 0, out)
        self.assertNotIn("note:", out)
        self.assertEqual(self.server(".mcp.json")["playwright"]["command"], "mine")

    def test_a_toml_mcp_file_the_user_owns_gets_the_table_to_add_unless_it_names_the_server(self):
        own = self.ws / ".codex/config.toml"
        own.parent.mkdir()
        own.write_text('model = "x"\n', encoding="utf-8")
        code, out = self.run_cli("init", "--host", "codex")
        self.assertEqual(code, 0, out)
        self.assertIn(".codex/config.toml: exists and was not created by", out)
        self.assertIn("[mcp_servers.playwright]", out)
        self.assertEqual(own.read_text(encoding="utf-8"), 'model = "x"\n')
        self.assertNotIn(".codex/config.toml", self.manifest().get("mcpFiles", {}))
        named = (
            '[mcp_servers."playwright"]\ncommand = "mine"\n',
            'mcp_servers.playwright.command = "mine"\n',
            '[mcp_servers]\nplaywright.command = "mine"\n',
            '[mcp_servers]\nplaywright = { command = "mine" }\n',
        )
        for text in named:
            with self.subTest(text=text):
                own.write_text(text, encoding="utf-8")
                code, out = self.run_cli("sync")
                self.assertEqual(code, 0, out)
                self.assertNotIn("note:", out)
        # The same key under another table names a different setting.
        for text in ('[mcp_servers.other]\nplaywright = 1\n', '[profiles]\nplaywright.command = "mine"\n'):
            with self.subTest(text=text):
                own.write_text(text, encoding="utf-8")
                code, out = self.run_cli("sync")
                self.assertEqual(code, 0, out)
                self.assertIn("[mcp_servers.playwright]", out)

    def test_removing_a_host_deletes_the_mcp_file_only_while_it_is_unedited(self):
        self.assertEqual(self.run_cli("init", "--host", "claude,gemini")[0], 0)
        self.assertEqual(self.run_cli("remove", "--host", "gemini")[0], 0)
        self.assertFalse((self.ws / ".gemini").exists())
        self.assertTrue((self.ws / ".mcp.json").is_file())
        self.assertEqual(sorted(self.manifest()["mcpFiles"]), [".mcp.json"])

    def test_the_mcp_command_keeps_the_protocol_stream_clean_when_it_cannot_start_the_server(self):
        empty = self.temp / "empty-path"
        empty.mkdir()
        # The child's PATH is empty, and POSIX resolves the program by that PATH, so name node by its full path.
        result = subprocess.run([shutil.which("node"), str(self.package / "bin/pirl.mjs"), "mcp"], cwd=self.ws, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, encoding="utf-8", env={"PATH": str(empty), "SystemRoot": os.environ.get("SystemRoot", "")})
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def new_version(self, edit):
        package = make_package(self.temp / "package-b", version="9.9.9")
        edit(package)
        return package

    def test_update_keeps_local_improvements_and_merges_upstream_changes(self):
        self.assertEqual(self.run_cli("init", "--host", "claude")[0], 0)
        context = self.ws / ".pirl/CONTEXT.md"
        context.write_text(context.read_text(encoding="utf-8") + "\nA local improvement.\n", encoding="utf-8")

        def edit(package):
            text = (package / "CONTEXT.md").read_text(encoding="utf-8")
            (package / "CONTEXT.md").write_text("Upstream first line.\n" + text, encoding="utf-8")
            (package / ".skills/pirl-plan/new-file.md").write_text("new\n", encoding="utf-8")

        code, out = self.run_cli("update", "--base-dir", str(self.package), package=self.new_version(edit))
        self.assertEqual(code, 0, out)
        merged = context.read_text(encoding="utf-8")
        self.assertTrue(merged.startswith("Upstream first line.\n"))
        self.assertIn("A local improvement.", merged)
        self.assertTrue((self.ws / ".pirl/.skills/pirl-plan/new-file.md").is_file())
        self.assertEqual(self.manifest()["version"], "9.9.9")
        self.assertIn("Upstream first line.", (self.ws / ".claude/rules/pirl.md").read_text(encoding="utf-8"))
        self.assertFalse((self.ws / ".pirl/.tmp").exists())

    def test_update_stops_on_conflicts_until_they_are_resolved(self):
        self.assertEqual(self.run_cli("init", "--host", "claude")[0], 0)
        agents = self.ws / ".pirl/AGENTS.md"
        original = agents.read_text(encoding="utf-8")
        first = original.splitlines()[0]
        agents.write_text(original.replace(first, "# Local title", 1), encoding="utf-8")
        before = agents.read_text(encoding="utf-8")

        def edit(package):
            (package / "AGENTS.md").write_text(original.replace(first, "# Upstream title", 1), encoding="utf-8")

        package = self.new_version(edit)
        code, out = self.run_cli("update", "--base-dir", str(self.package), package=package)
        self.assertEqual(code, 2, out)
        self.assertEqual(agents.read_text(encoding="utf-8"), before)
        self.assertEqual(self.manifest()["version"], PACKAGE["version"])
        staged = self.ws / ".pirl/.tmp/update/files/AGENTS.md"
        self.assertIn("<<<<<<< local", staged.read_text(encoding="utf-8"))
        self.assertNotEqual(self.run_cli("update", "--continue", package=package)[0], 0)
        staged.write_text(original.replace(first, "# Merged title", 1), encoding="utf-8")
        code, out = self.run_cli("update", "--continue", package=self.ws / ".pirl")
        self.assertEqual(code, 0, out)
        self.assertTrue(agents.read_text(encoding="utf-8").startswith("# Merged title"))
        self.assertEqual(self.manifest()["version"], "9.9.9")


if __name__ == "__main__":
    unittest.main()
