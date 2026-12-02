# EDL Team 6

- Default focus: A (simulation, observation/action, IK, contact physics and task validation).
- Current roles (user update 2026-12-02): A 박진성, simulation/observation/action/task physics; B 장건호, reward/SAC/evaluation; C 이효진, vision/ROS/real robot. This overrides the original proposal assignments.
- Changes to the shared environment or hardware contract must explain their reason and effect in project documentation.
- The current 26D observation / 6D action interface is a simulation prototype. Object XYZ/yaw come from simulator state; real-camera estimation is unimplemented.
- Manual scripted success (8/10 validation trials) is separate from learned-policy performance. Do not report it as an RL result.
- Keep original starter files byte-identical; model provenance and evaluator checks depend on their hashes.
- Use the project `.venv`. Run `python -m unittest discover -s tests -v` with that interpreter.
- Run long experiments in a normal terminal via `scripts/run_experiment.py`; managed chat sessions previously ended a run at 9,000 steps.
- Never overwrite existing experiment directories. Resume into a new run name; record that the interrupted episode resets.
- Keep `course_materials`, `.venv`, `.tooling`, `runs`, model outputs and logs out of ordinary Git commits.
- User instructions and current measured results take precedence over stale progress notes.

- Team coordination: use docs/coordination/README.md. Maintain one role handoff file (A_environment/B_training/C_hardware); daily Notepad/lab-report creation is optional. Default to direct main commits/pushes for tested owner-scoped changes; follow the file ownership matrix there. A integrates shared files; contract changes require affected-role evidence in handoff commits or PRs. Use branches/PRs for unfinished experiments or required review; preserve existing reports and never mark unverified hardware or team agreement as confirmed.
