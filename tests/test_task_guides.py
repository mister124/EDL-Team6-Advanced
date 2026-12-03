"""All dashboard tasks must open usable AI-first/manual-second instructions.

This test file uses only stdlib so the README workflow needs no robot/ML stack.
"""

import ast
from pathlib import Path
import posixpath
import re
import unittest

from scripts import update_team_dashboard as dashboard


class TaskGuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.materials, cls.tasks = dashboard.load_status(dashboard.ROOT)
        cls.guide_paths = [dashboard.ROOT / f"docs/practice/tasks/{role}.md" for role in dashboard.ROLES]

    def test_every_task_links_to_its_own_two_track_section(self):
        found = set()
        for task in self.tasks:
            with self.subTest(task=task.id):
                match = re.fullmatch(r"\[([^\]]+)\]\(([^)]+)\)", task.title)
                self.assertIsNotNone(match, "Task title must be a clickable guide link")
                path, fragment = match.group(2).split("#")
                self.assertEqual(fragment, task.id.lower())
                file = (dashboard.ROOT / task.source).parent / path
                self.assertEqual(file.resolve(), (dashboard.ROOT / f"docs/practice/tasks/{task.role}.md").resolve())
                content = file.read_text(encoding="utf-8")
                headings = list(re.finditer(r"(?m)^## ([ABC]-[PL][1-9]\d*)\s*$", content))
                sections = {h.group(1): content[h.start():headings[i+1].start() if i+1 < len(headings) else len(content)]
                            for i, h in enumerate(headings)}
                self.assertIn(task.id, sections)
                section = sections[task.id]
                output_heading = "### 이 작업을 마치면 나오는 결과 자료"
                self.assertLess(section.index(output_heading), section.index("### 트랙 1."))
                output_summary = section.split(output_heading, 1)[1].split("### 트랙 1.", 1)[0]
                for key in task.outputs:
                    self.assertIn(f"`{key}`", output_summary)
                    self.assertIn("결과 자료 ID: " + ",".join(task.outputs), section)
                self.assertLess(section.index("### 트랙 1."), section.index("### 트랙 2."))
                self.assertLess(section.index("```text"), section.index("### 트랙 2."))
                for heading in ["#### 목표·기기·필요 자료", "#### 진행 순서", "#### 완료 기준·상태 갱신", "#### 막혔을 때"]:
                    self.assertIn(heading, section)
                self.assertIn(f"작업 ID는 {task.id}", section)
                for key in task.needs:
                    self.assertIn(key, section)
                found.add(task.id)
        guide_ids = {match.group(1) for path in self.guide_paths
                     for match in re.finditer(r"(?m)^## ([ABC]-[PL][1-9]\d*)\s*$", path.read_text(encoding="utf-8"))}
        self.assertEqual(found, guide_ids)

    def test_readme_links_are_rebased_from_role_file_to_repository_root(self):
        rendered = dashboard.render(self.materials, self.tasks)
        for task in self.tasks:
            self.assertIn(f"docs/practice/tasks/{task.role}.md#{task.id.lower()}", rendered)
        self.assertNotIn("](../practice/tasks/", rendered)

    def test_repository_commands_refer_to_existing_cli_flags(self):
        paths = self.guide_paths + [dashboard.ROOT / "docs/practice/ai_task_workflow.md"]
        checked = 0
        for guide in paths:
            content = guide.read_text(encoding="utf-8")
            for code in re.findall(r"```(?:powershell|bash)\n(.*?)\n```", content, re.S):
                for line in code.splitlines():
                    script = re.search(r"\b(scripts/[a-z_]+\.py)\b", line)
                    module = re.search(r"-m (edl_advanced\.[a-z_]+)\b", line)
                    if not script and not module:
                        continue
                    relative = script.group(1) if script else module.group(1).replace(".", "/") + ".py"
                    source = dashboard.ROOT / relative
                    self.assertTrue(source.is_file(), f"Nonexistent command in {guide.name}: {line}")
                    allowed = {"--help"}
                    for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
                        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "add_argument":
                            allowed.update(arg.value for arg in node.args if isinstance(arg, ast.Constant)
                                           and isinstance(arg.value, str) and arg.value.startswith("--"))
                    for flag in re.findall(r"--[a-z][a-z0-9-]*", line):
                        self.assertIn(flag, allowed, f"Unsupported flag in {guide.name}: {line}")
                    checked += 1
        self.assertGreater(checked, 20)

    def test_common_guide_is_ai_first_and_fences_are_balanced(self):
        common = dashboard.ROOT / "docs/practice/ai_task_workflow.md"
        text = common.read_text(encoding="utf-8")
        self.assertLess(text.index("## 트랙 1."), text.index("## 트랙 2."))
        for path in self.guide_paths + [common]:
            self.assertEqual(len(re.findall(r"(?m)^```", path.read_text(encoding="utf-8"))) % 2, 0, str(path))

    def test_local_markdown_targets_exist(self):
        for path in self.guide_paths + [dashboard.ROOT / "docs/practice/ai_task_workflow.md"]:
            for target in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                if target.startswith("#") or re.match(r"[a-zA-Z][\w+.-]*:", target):
                    continue
                relative = target.split("#")[0]
                self.assertTrue((path.parent / relative).exists(), f"Broken link: {path.name}: {target}")


if __name__ == "__main__":
    unittest.main()
