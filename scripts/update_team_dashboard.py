"""Render README checklists from the three role handoff files (stdlib only).

Completion and material availability are declarations with evidence, never
inferred from a pushed file, a task title, or the existence of a model path.
"""

import argparse
from dataclasses import dataclass
from pathlib import Path
import posixpath
import re

ROOT = Path(__file__).resolve().parents[1]
ROLES = {
    "A": ("박진성", "docs/coordination/A_environment.md"),
    "B": ("장건호", "docs/coordination/B_training.md"),
    "C": ("이효진", "docs/coordination/C_hardware.md"),
}
STATES = ("확보", "일부", "미확인", "미확보")
START, END = "<!-- TEAM_DASHBOARD_START -->", "<!-- TEAM_DASHBOARD_END -->"


@dataclass
class Material:
    id: str
    title: str
    status: str
    evidence: str
    role: str
    source: str


@dataclass
class Task:
    id: str
    phase: str
    title: str
    device: str
    needs: list
    outputs: list
    done: bool
    evidence: str
    role: str
    source: str


def block(text, start, end):
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError(f"Exactly one {start} and {end} is required")
    before, rest = text.split(start)
    if end not in rest:
        raise ValueError("Dashboard markers are out of order")
    inside, after = rest.split(end)
    return before, inside, after


def table(text, kind, columns):
    _, inside, _ = block(text, f"<!-- TEAM_{kind}_START -->", f"<!-- TEAM_{kind}_END -->")
    lines = [line.strip() for line in inside.splitlines() if line.strip().startswith("|")]
    if len(lines) < 3:
        raise ValueError(f"{kind}: header, separator and at least one data row required")
    rows = []
    for line in lines:
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) != columns:
            raise ValueError(f"{kind}: expected {columns} columns: {line}")
        rows.append(cells)
    if not all(re.fullmatch(r":?-+:?", cell) for cell in rows[1]):
        raise ValueError(f"{kind}: invalid table separator")
    return rows[2:]


def has_evidence(value):
    return bool(value.strip()) and value.strip() not in ("-", "미등록", "미확인", "없음", "TODO")


def load_status(root):
    materials, tasks = {}, []
    ids = set()
    for role, (_, source) in ROLES.items():
        text = (root / source).read_text(encoding="utf-8")
        for key, title, status, evidence in table(text, "MATERIALS", 4):
            if not re.fullmatch(role + r"-R[1-9]\d*", key) or key in ids:
                raise ValueError(f"Duplicate or invalid material id: {key}")
            if status not in STATES or (status == "확보" and not has_evidence(evidence)):
                raise ValueError(f"Invalid material status or missing evidence: {key}")
            ids.add(key)
            materials[key] = Material(key, title, status, evidence, role, source)
        for key, phase, title, device, needs, outputs, checked, evidence in table(text, "TASKS", 8):
            if phase not in ("이전", "현장"):
                raise ValueError(f"Invalid phase: {key}")
            prefix = "P" if phase == "이전" else "L"
            if not re.fullmatch(role + "-" + prefix + r"[1-9]\d*", key) or key in ids:
                raise ValueError(f"Duplicate or invalid task id: {key}")
            if checked not in ("[ ]", "[x]", "[X]") or not title or not device:
                raise ValueError(f"Invalid task row: {key}")
            dependencies = [part.strip() for part in needs.split(",") if part.strip()]
            if not dependencies or len(dependencies) != len(set(dependencies)):
                raise ValueError(f"Missing or duplicate material requirements: {key}")
            results = [part.strip() for part in outputs.split(",") if part.strip()]
            if not results or len(results) != len(set(results)):
                raise ValueError(f"Missing or duplicate material outputs: {key}")
            done = checked.lower() == "[x]"
            if done and not has_evidence(evidence):
                raise ValueError(f"Completed task needs evidence: {key}")
            ids.add(key)
            tasks.append(Task(key, phase, title, device, dependencies, results, done, evidence, role, source))
    for task in tasks:
        for key in task.needs:
            if key not in materials:
                raise ValueError(f"Unknown material {key} required by {task.id}")
            if task.done and materials[key].status != "확보":
                raise ValueError(f"Completed task {task.id} has unavailable material {key}")
        for key in task.outputs:
            if key not in materials:
                raise ValueError(f"Unknown output material {key} from {task.id}")
            if materials[key].role != task.role:
                raise ValueError(f"Output material {key} is not owned by {task.role}: {task.id}")
    return materials, tasks


def readiness(task, materials):
    if task.done:
        return "완료"
    states = [materials[key].status for key in task.needs]
    if all(state == "확보" for state in states):
        return "진행 가능" if task.phase == "이전" else "실습실에서 진행"
    if "미확보" in states:
        return "자료 대기"
    if "미확인" in states:
        return "자료 확인 필요"
    return "추가 자료 필요"


def root_links(text, source):
    """Make handoff-relative evidence links valid in the root README."""
    def replace(match):
        label, target = match.groups()
        if re.match(r"[a-zA-Z][\w+.-]*:", target):
            return match.group(0)
        path, sep, anchor = target.partition("#")
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(source), path)) if path else source
        if resolved.startswith("../") or resolved.startswith("/"):
            raise ValueError(f"Evidence link outside repository: {target}")
        return f"[{label}]({resolved}{sep}{anchor})"
    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", replace, text)


def render(materials, tasks):
    lines = [
        "현재 담당 문서의 체크와 근거를 반영한 상태입니다. **빈 체크는 미완료**, 진행 가능 표시는 필요한 자료의 상태로 계산합니다.",
        "실습실 작업은 현장 접근이 필요합니다. 확보된 자료라도 모델·로그가 원래 PC에만 있으면 별도 전달해야 합니다.",
        "**필요**는 시작에 쓰는 입력, **결과**는 작업을 마치며 생성·갱신할 자료 ID입니다. 결과 표시는 계획이며 자동 확보를 뜻하지 않습니다.",
        "",
    ]
    for phase, heading in (("이전", "실습실 가기 전"), ("현장", "실습실에서 이어서")):
        lines += [f"### {heading}", ""]
        for role, (name, source) in ROLES.items():
            selected = [task for task in tasks if task.phase == phase and task.role == role]
            lines += [f"**{role} {name}** · [상태 갱신]({source})", ""]
            for task in selected:
                needs = ", ".join(f"`{key}` {materials[key].status}" for key in task.needs)
                outputs = ", ".join(f"`{key}`" for key in task.outputs)
                mark = "x" if task.done else " "
                evidence = root_links(task.evidence, source)
                title = root_links(task.title, source)
                lines.append(f"- [{mark}] **{title}** — **{readiness(task, materials)}**. 기기: {task.device}. 필요: {needs}. **결과: {outputs}**. {evidence}")
            lines.append("")
    lines += ["### 필요한 자료와 현재 확보 상태", "",
              "`확보`는 근거/공유 위치가 확인된 상태, `일부`는 준비 자료만 있는 상태, `미확인`은 담당의 보유 여부 확인이 필요한 상태, `미확보`는 아직 준비되지 않은 상태입니다.",
              "", "| 자료 ID | 자료·결과 | 현재 상태 | 근거·공유 위치 / 추가로 받을 내용 |",
              "| --- | --- | --- | --- |"]
    for material in materials.values():
        lines.append(f"| `{material.id}` ({material.role}) | {material.title} | **{material.status}** | {root_links(material.evidence, material.source)} |")
    return "\n".join(lines)


def updated_readme(root):
    materials, tasks = load_status(root)
    readme = (root / "README.md").read_text(encoding="utf-8")
    before, _, after = block(readme, START, END)
    return before + START + "\n\n" + render(materials, tasks) + "\n\n" + END + after


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if README differs; do not change files")
    args = parser.parse_args()
    try:
        target = updated_readme(ROOT)
        current = (ROOT / "README.md").read_text(encoding="utf-8")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    if target == current:
        print("Team dashboard is up to date.")
        return 0
    if args.check:
        print("Team dashboard is stale. Run: python scripts/update_team_dashboard.py")
        return 1
    (ROOT / "README.md").write_text(target, encoding="utf-8", newline="\n")
    print("Updated README task and material dashboard.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
