"""Progress rendering must propagate evidence without inventing completion."""

from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import update_team_dashboard as dashboard


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="edl-dashboard-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        (self.root / "docs/coordination").mkdir(parents=True)
        for role, (_, source) in dashboard.ROLES.items():
            status = "확보" if role == "A" else "미확인"
            tasks = [(f"{role}-P1", "이전", f"{role} preparation", "개인 PC", f"{role}-R1", "[ ]", "미등록"),
                     (f"{role}-L1", "현장", f"{role} lab", "Jetson", f"{role}-R1", "[ ]", "미등록")]
            if role == "A":
                tasks[0] = ("A-P1", "이전", "A preparation", "개인 PC", "A-R1", "[x]", "실행 근거 확인")
                tasks.append(("A-P2", "이전", "A needs B model", "개인 PC", "B-R1", "[ ]", "미등록"))
            text = "\n".join([
                f"# {role}", "<!-- TEAM_MATERIALS_START -->",
                "| ID | 자료 | 상태 | 근거 |", "| --- | --- | --- | --- |",
                f"| {role}-R1 | {role} material | {status} | [spec](../practice/contract.md) |",
                "<!-- TEAM_MATERIALS_END -->", "<!-- TEAM_TASKS_START -->",
                "| ID | 구간 | 작업 | 기기 | 입력 자료 | 결과 자료 | 완료 | 근거 |", "| --- | --- | --- | --- | --- | --- | --- | --- |",
                *["| " + " | ".join(row[:5] + (f"{role}-R1",) + row[5:]) + " |" for row in tasks], "<!-- TEAM_TASKS_END -->", "",
            ])
            (self.root / source).write_text(text, encoding="utf-8")
        (self.root / "README.md").write_text(f"KEEP BEFORE\n{dashboard.START}\nstale\n{dashboard.END}\nKEEP AFTER\n", encoding="utf-8")

    def edit(self, role, old, new):
        path = self.root / dashboard.ROLES[role][1]
        content = path.read_text(encoding="utf-8")
        self.assertIn(old, content)
        path.write_text(content.replace(old, new), encoding="utf-8")

    def test_render_preserves_surrounding_readme_and_fixes_relative_links(self):
        rendered = dashboard.updated_readme(self.root)
        self.assertTrue(rendered.startswith("KEEP BEFORE\n"))
        self.assertTrue(rendered.endswith("\nKEEP AFTER\n"))
        self.assertIn("- [x] **A preparation**", rendered)
        self.assertIn("[spec](docs/practice/contract.md)", rendered)
        self.assertIn("**실습실에서 진행**", rendered)

    def test_b_material_update_unblocks_a_without_completing_its_task(self):
        materials, tasks = dashboard.load_status(self.root)
        task = next(task for task in tasks if task.id == "A-P2")
        self.assertEqual(dashboard.readiness(task, materials), "자료 확인 필요")
        self.edit("B", "B material | 미확인", "B material | 확보")
        materials, tasks = dashboard.load_status(self.root)
        task = next(task for task in tasks if task.id == "A-P2")
        self.assertEqual(dashboard.readiness(task, materials), "진행 가능")
        self.assertFalse(task.done)
        self.assertIn("- [ ] **A needs B model**", dashboard.updated_readme(self.root))

    def test_unverified_hardware_cannot_be_marked_complete(self):
        self.edit("C", "C-R1 | [ ] | 미등록", "C-R1 | [x] | 실측 기록")
        with self.assertRaisesRegex(ValueError, "unavailable material"):
            dashboard.updated_readme(self.root)

    def test_completion_and_available_material_require_evidence(self):
        self.edit("A", "[x] | 실행 근거 확인", "[x] | 미등록")
        with self.assertRaisesRegex(ValueError, "needs evidence"):
            dashboard.load_status(self.root)
        self.edit("A", "[x] | 미등록", "[x] | 실행 근거 확인")
        self.edit("B", "B material | 미확인 | [spec](../practice/contract.md)", "B material | 확보 | 미등록")
        with self.assertRaisesRegex(ValueError, "missing evidence"):
            dashboard.load_status(self.root)

    def test_unknown_dependency_and_duplicate_markers_fail(self):
        self.edit("A", "B-R1 | A-R1 | [ ]", "B-R99 | A-R1 | [ ]")
        with self.assertRaisesRegex(ValueError, "Unknown material"):
            dashboard.load_status(self.root)
        self.edit("A", "B-R99 | A-R1 | [ ]", "B-R1 | A-R1 | [ ]")
        self.edit("A", "# A", "# A\n<!-- TEAM_TASKS_START -->")
        with self.assertRaisesRegex(ValueError, "Exactly one"):
            dashboard.load_status(self.root)

    def test_check_is_read_only_and_generation_is_idempotent(self):
        readme = self.root / "README.md"
        before = readme.read_bytes()
        with patch.object(dashboard, "ROOT", self.root), redirect_stdout(io.StringIO()):
            with patch("sys.argv", ["dashboard", "--check"]):
                self.assertEqual(dashboard.main(), 1)
            self.assertEqual(readme.read_bytes(), before)
            with patch("sys.argv", ["dashboard"]):
                self.assertEqual(dashboard.main(), 0)
            generated = readme.read_bytes()
            with patch("sys.argv", ["dashboard", "--check"]):
                self.assertEqual(dashboard.main(), 0)
            self.assertEqual(generated, readme.read_bytes())

    def test_repository_status_parses_even_before_readme_is_refreshed(self):
        # Role-only pushes intentionally leave README stale until Actions runs.
        materials, tasks = dashboard.load_status(dashboard.ROOT)
        self.assertEqual({task.role for task in tasks}, {"A", "B", "C"})
        self.assertTrue(materials)
        self.assertIn("실습실 가기 전", dashboard.render(materials, tasks))

    def test_planned_output_does_not_secure_material_or_complete_task(self):
        materials, tasks = dashboard.load_status(self.root)
        task = next(task for task in tasks if task.id == "B-P1")
        self.assertEqual(task.outputs, ["B-R1"])
        self.assertEqual(materials["B-R1"].status, "미확인")
        self.assertFalse(task.done)
        self.assertIn("**결과: `B-R1`**", dashboard.render(materials, tasks))

    def test_unknown_duplicate_and_cross_role_outputs_are_rejected(self):
        self.edit("A", "B-R1 | A-R1 | [ ]", "B-R1 | A-R99 | [ ]")
        with self.assertRaisesRegex(ValueError, "Unknown output material"):
            dashboard.load_status(self.root)
        self.edit("A", "B-R1 | A-R99 | [ ]", "B-R1 | A-R1,A-R1 | [ ]")
        with self.assertRaisesRegex(ValueError, "duplicate material outputs"):
            dashboard.load_status(self.root)
        self.edit("A", "B-R1 | A-R1,A-R1 | [ ]", "B-R1 | B-R1 | [ ]")
        with self.assertRaisesRegex(ValueError, "not owned"):
            dashboard.load_status(self.root)


if __name__ == "__main__":
    unittest.main()
