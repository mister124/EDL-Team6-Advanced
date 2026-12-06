"""Record a trusted policy against its evaluation JSON. Install PyAV for MP4 output."""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys
import tempfile

import gymnasium as gym
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from edl_advanced import evaluate
from edl_advanced import policy_review
from edl_advanced.env import ENVIRONMENT_VERSION
from edl_advanced.environment_factory import controller_from_snapshot, make_environment
from edl_advanced.evaluate import evaluate_model, resolve_policy_device, verify_run_sources
from edl_advanced.policy_review import gradient_updates, load_run_policy, require_learned_actions, run_is_smoke


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_evaluation_source(evaluation, config_sha):
    if evaluation.get("evaluator_source_sha256") != digest(Path(evaluate.__file__)):
        raise ValueError("Evaluator SHA256 missing or different; produce a new JSON with edl_advanced.evaluate")
    if "policy_review" in evaluation and evaluation.get("policy_review_source_sha256") != digest(Path(policy_review.__file__)):
        raise ValueError("Policy review SHA256 missing or different; produce a new evaluation JSON")
    if "run_config_sha256" in evaluation and evaluation["run_config_sha256"] != config_sha:
        raise ValueError("Saved run configuration SHA256 differs from evaluation")
    if evaluation["environment_version"] != ENVIRONMENT_VERSION:
        raise ValueError("Evaluation uses a different environment version")


def check_evaluated_policy(model, evaluation):
    if model.num_timesteps != evaluation["model_timesteps"] or gradient_updates(model) != evaluation["gradient_updates"]:
        raise ValueError("Loaded policy training counters differ from evaluation")


def recording_seeds(evaluation, final, smoke):
    seeds = [trial["seed"] for trial in evaluation["trials"]]
    if final and smoke:
        raise ValueError("A smoke policy cannot be used for final recording")
    if evaluation["final_seed_evaluation"] != final or evaluation["smoke_model"] != smoke:
        raise ValueError("Evaluation mode or smoke status differs from recording request")
    if final and seeds != list(range(10)):
        raise ValueError("Final recording requires all trials in seed order 0..9")
    if not final and not (1 <= len(seeds) <= 10 and len(set(seeds)) == len(seeds) and min(seeds) >= 10):
        raise ValueError("Development recording requires 1..10 distinct validation seeds >=10")
    if final and not evaluation.get("policy_review", {}).get("final_action_gate_passed", False):
        raise ValueError("Final recording requires a fresh learned-action policy review")
    if not evaluation.get("learned_policy_used", evaluation.get("rl_policy_used", False)) or evaluation["episodes"] != len(seeds):
        raise ValueError("Expected a complete learned-policy evaluation")
    return seeds


def verify_replay(expected, actual):
    if expected["episodes"] != actual["episodes"] or expected["successes"] != actual["successes"]:
        raise ValueError("Recorded trial counts or success counts differ from evaluation")
    for reference, replay in zip(expected["trials"], actual["trials"]):
        for key in ("seed", "steps", "success", "termination_reason", "grasped", "lifted"):
            if replay[key] != reference[key]:
                raise ValueError(f"Recorded {key} differs for seed {replay['seed']}")
        for key in ("initial_cube_pose", "elapsed_s", "hold_elapsed_s", "final_cube_xyz", "episode_return"):
            if not np.allclose(replay[key], reference[key], atol=1e-7, rtol=1e-7):
                raise ValueError(f"Recorded {key} differs for seed {replay['seed']}")


class RecordingEnvironment(gym.Wrapper):
    """Observe the evaluator's unmodified resets and steps, including short terminal steps."""

    def __init__(self, env, write_frame, mode):
        super().__init__(env)
        self.interface_signature = env.interface_signature
        self.write_frame = write_frame
        self.mode = mode
        self.trial = 0
        self.start_tick = 0
        self.next_tick = 0
        self.font = ImageFont.load_default(size=18)

    def capture(self, info):
        scene = Image.fromarray(self.env.render())
        canvas = Image.new("RGB", (scene.width, scene.height + 40), "#18212a")
        canvas.paste(scene)
        label = f"{self.mode}   Trial {self.trial}   Seed {self.seed}   {info['elapsed_s']:.3f} s   {info['termination_reason']}"
        ImageDraw.Draw(canvas).text((12, scene.height + 8), label, font=self.font, fill="white")
        self.write_frame(canvas, self.start_tick + self.env.physics_steps)

    def reset(self, *, seed=None, options=None):
        obs, info = self.env.reset(seed=seed, options=options)
        self.trial += 1
        self.seed = seed
        self.start_tick = self.next_tick
        self.capture(info)
        return obs, info

    def step(self, action):
        result = self.env.step(action)
        _, _, terminated, truncated, info = result
        self.capture(info)
        if terminated or truncated:
            # Display the terminal state for one control interval before the next trial.
            self.next_tick = self.start_tick + self.env.physics_steps + self.env.control["frame_skip"]
        return result


def summary_card(size, mode, result):
    image = Image.new("RGB", size, "#18212a")
    draw = ImageDraw.Draw(image)
    draw.text((24, 20), f"{mode}   {result['successes']}/{result['episodes']} successful ({result['success_rate']:.0%})",
              font=ImageFont.load_default(size=25), fill="white")
    font = ImageFont.load_default(size=19)
    for index, row in enumerate(result["trials"], start=1):
        status = "PASS" if row["success"] else "FAIL"
        text = f"{index:2}    Seed {row['seed']}    {status}    {row['elapsed_s']:.3f} s    {row['termination_reason']}"
        draw.text((24, 34 + 36 * index), text, font=font, fill="white")
    return image


def encode(path, model, env, seeds, mode, evaluation):
    import av

    tick = Fraction(str(env.model.opt.timestep))
    frame_skip = env.control["frame_skip"]
    fps = 1 / (tick * frame_skip)
    # Presentation timestamps use physics ticks so an early terminal step is never stretched.
    with av.open(str(path), mode="w", format="mp4") as video:
        stream = video.add_stream("libx264", rate=fps)
        stream.time_base = stream.codec_context.time_base = tick
        stream.pix_fmt = "yuv420p"
        stream.options = {"preset": "veryfast", "crf": "20"}
        stream.codec_context.thread_count = 2
        frames = 0

        def write_frame(image, tick_index):
            nonlocal frames
            if frames == 0:
                stream.width, stream.height = image.size
            frame = av.VideoFrame.from_image(image)
            frame.pts, frame.time_base = tick_index, tick
            for packet in stream.encode(frame):
                video.mux(packet)
            frames += 1

        recording = RecordingEnvironment(env, write_frame, mode)
        result = evaluate_model(model, recording, seeds)
        verify_replay(evaluation, result)
        card = summary_card((stream.width, stream.height), mode, result)
        for index in range(max(1, round(3 * fps))):
            write_frame(card, recording.next_tick + index * frame_skip)
        for packet in stream.encode():
            video.mux(packet)
    return {"fps": float(fps), "physics_timestep_s": float(tick), "frame_skip": frame_skip,
            "encoded_frames": frames, "terminal_hold_control_intervals": 1,
            "summary_start_s": float(recording.next_tick * tick), "result": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--evaluation", type=Path, required=True, help="JSON produced by edl_advanced.evaluate")
    parser.add_argument("--output-dir", type=Path, required=True, help="New directory for policy.mp4 and recording.json")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--development", action="store_true", help="Use validation seeds; smoke policies allowed")
    group.add_argument("--final", action="store_true", help="Record all ten final seeds of the fixed policy")
    policy_args = parser.add_mutually_exclusive_group()
    policy_args.add_argument("--model", choices=("final", "best"), default="final")
    policy_args.add_argument("--policy", type=Path, help="Explicit trusted checkpoint ZIP inside the run")
    args = parser.parse_args()
    if args.output_dir.exists():
        parser.error("Output directory already exists; choose a new name")
    try:
        import av
    except ImportError:
        parser.error("Install the optional recorder dependency in the project .venv: python -m pip install av==16.1.0")
    import torch

    run = args.run_dir.resolve()
    verify_run_sources(run)
    config_path = run / "run_config.json"
    snapshot = json.loads(config_path.read_text(encoding="utf-8"))
    controller = controller_from_snapshot(snapshot)
    evaluation = json.loads(args.evaluation.read_text(encoding="utf-8"))
    config_sha = digest(config_path)
    check_evaluation_source(evaluation, config_sha)
    seeds = recording_seeds(evaluation, args.final, run_is_smoke(snapshot))
    policy = (args.policy or run / f"policy_{args.model}.zip").resolve()
    policy.relative_to(run)
    sha = digest(policy)
    if sha != evaluation["policy_sha256"] or controller != evaluation["controller"]:
        parser.error("Evaluation policy SHA256 or saved controller differs")
    mode = "FINAL" if args.final else "DEVELOPMENT"
    device = torch.device(evaluation.get("policy_device", "cpu"))
    torch.set_num_threads(1)
    model = load_run_policy(policy, snapshot, resolve_policy_device(device.type))
    if args.final:
        require_learned_actions(model)
    check_evaluated_policy(model, evaluation)
    env = make_environment(controller, config=snapshot["config"], reward_variant=snapshot["effective"]["reward_variant"],
                           render_mode="rgb_array")
    try:
        if env.interface_signature != snapshot["interface_signature"] or env.interface_signature != evaluation["interface_signature"]:
            parser.error("Reconstructed environment signature differs from saved run or evaluation")
        args.output_dir.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.output_dir.parent, prefix=".record-policy-") as staging:
            bundle = Path(staging) / "recording"
            bundle.mkdir()
            mp4 = bundle / "policy.mp4"
            metadata = encode(mp4, model, env, seeds, mode, evaluation)
            metadata.update(mode=mode, policy_sha256=sha, policy_device=str(next(model.policy.parameters()).device),
                            policy_file=str(policy), controller=controller, interface_signature=env.interface_signature,
                            model_timesteps=int(model.num_timesteps), gradient_updates=int(model._n_updates),
                            environment_version=ENVIRONMENT_VERSION, evaluator_source_sha256=evaluation["evaluator_source_sha256"],
                            run_config_sha256=config_sha, evaluation_sha256=digest(args.evaluation),
                            recorder_sha256=digest(Path(__file__)), pyav_version=av.__version__, video_sha256=digest(mp4))
            manifest = bundle / "recording.json"
            manifest.write_text(json.dumps(metadata, indent=2, allow_nan=False), encoding="utf-8")
            if args.output_dir.exists():
                raise FileExistsError(f"Recording destination now exists: {args.output_dir}")
            # Same filesystem; a competing completed recording is always a non-empty directory.
            bundle.rename(args.output_dir)
        print(f"{mode}: {len(seeds)} trials, {metadata['encoded_frames']} frames; {args.output_dir / 'policy.mp4'}")
    finally:
        env.close()


if __name__ == "__main__":
    main()
