"""Run a road study sequentially and resume it in the same output directory."""

import argparse
import json
import os
import re
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]


def atomic_write(path, data):
    with NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(data)
            stream.close()
            os.replace(temporary, path)
        finally:
            stream.close()
            temporary.unlink(missing_ok=True)


def file_hash(path):
    try:
        return sha256(path.read_bytes()).hexdigest()
    except FileNotFoundError:
        return None


def run_batch(study_path, deployment_dir, output_dir, *, rt=False):
    from backend.verify_road_joint import evaluate, serialize_json
    from backend.research_road_cases import FREE_SPACE_ID, free_space_deployment, trace_deployment

    study_bytes = study_path.read_bytes()
    study = json.loads(study_bytes)
    if study.get("schema_version") != 1 or not study.get("scenes"):
        raise ValueError("Expected a version 1 road study with at least one scene.")

    configs, outputs, deployments = {}, {}, {}
    input_paths = {study_path.resolve()}
    seen_ids = set()
    for scene in study["scenes"]:
        scene_id = scene["id"]
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", scene_id) or scene_id.lower() in seen_ids:
            raise ValueError(f"Invalid or duplicate study scene ID: {scene_id!r}.")
        seen_ids.add(scene_id.lower())
        config_path = ROOT / scene["case"]
        input_paths.add(config_path.resolve())
        configs[scene_id] = config_path.read_bytes()
        outputs[scene_id] = output_dir / f"{scene_id}-joint.json"
        deployments[scene_id] = (output_dir if rt else deployment_dir) / f"{scene_id}-deployment.json"

    state_path = output_dir / "batch-state.json"
    write_paths = [state_path, *outputs.values()]
    if rt:
        write_paths.extend(deployments.values())
    else:
        input_paths.update(path.resolve() for path in deployments.values())
    if input_paths.intersection(path.resolve() for path in write_paths):
        raise ValueError("Batch output paths must differ from study, configuration and input deployment paths.")

    identity = {"schema_version": 1, "study_sha256": sha256(study_bytes).hexdigest(),
                "mode": "rt" if rt else "cpu_replay",
                "config_sha256": {key: sha256(data).hexdigest() for key, data in configs.items()}}
    output_dir.mkdir(parents=True, exist_ok=True)
    records = {}
    if state_path.exists():
        state = json.loads(state_path.read_bytes())
        for key, value in identity.items():
            if state.get(key) != value:
                raise ValueError(f"Batch {key} changed. Use a new output directory.")
        records = {record["id"]: record for record in state["scenes"]}
    else:
        atomic_write(state_path, serialize_json({**identity, "scenes": []}))

    for scene_id, config_bytes in configs.items():
        started = perf_counter()
        record = {"id": scene_id, "config_sha256": identity["config_sha256"][scene_id],
                  "deployment_sha256": None, "output_sha256": None, "status": "failed", "error": None}
        prior = records.get(scene_id, {})
        output, deployment = outputs[scene_id], deployments[scene_id]
        try:
            deployment_bytes = deployment.read_bytes() if not rt or deployment.is_file() else None
            if deployment_bytes is not None:
                record["deployment_sha256"] = sha256(deployment_bytes).hexdigest()
            if (prior.get("status") == "completed"
                    and prior.get("config_sha256") == record["config_sha256"]
                    and record["deployment_sha256"] is not None
                    and prior.get("deployment_sha256") == record["deployment_sha256"]
                    and prior.get("output_sha256") is not None
                    and prior["output_sha256"] == file_hash(output)):
                print(f"{scene_id}: skipped (verified)", flush=True)
                continue

            configuration = json.loads(config_bytes)
            if configuration.get("schema_version") != 1:
                raise ValueError("Unsupported road experiment configuration.")
            if rt:
                record["deployment_sha256"] = None
                analytic = configuration["scene_id"] == FREE_SPACE_ID
                traced = (free_space_deployment if analytic else trace_deployment)(configuration)
                if not analytic and not traced["variant"].startswith("cuda_"):
                    raise RuntimeError(f"--rt requires CUDA, got {traced['variant']}.")
                deployment_bytes = serialize_json(traced)
                atomic_write(deployment, deployment_bytes)
                record["deployment_sha256"] = sha256(deployment_bytes).hexdigest()
            result = serialize_json(evaluate(configuration, deployment_bytes))
            atomic_write(output, result)
            record.update(status="completed", output_sha256=sha256(result).hexdigest())
        except (Exception, KeyboardInterrupt) as error:
            record["error"] = f"{type(error).__name__}: {error}".rstrip(": ")
            raise
        finally:
            if record["status"] == "completed" or record["error"] is not None:
                record["elapsed_ms"] = round((perf_counter() - started) * 1000, 3)
                records[scene_id] = record
                atomic_write(state_path, serialize_json({**identity, "scenes": list(records.values())}))
        print(f"{scene_id}: completed ({record['elapsed_ms']} ms)", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True, help="Study JSON with repository-relative case paths.")
    parser.add_argument("--deployment-dir", type=Path, help="Directory of CPU replay deployments (required without --rt).")
    parser.add_argument("--output-dir", type=Path, required=True, help="Batch state, joint results and new RT deployments.")
    parser.add_argument("--rt", action="store_true", help="Trace road deployments with CUDA instead of replaying them.")
    args = parser.parse_args()
    if not args.rt and args.deployment_dir is None:
        parser.error("--deployment-dir is required unless --rt is set.")
    try:
        run_batch(args.study, args.deployment_dir, args.output_dir, rt=args.rt)
    except KeyboardInterrupt:
        parser.exit(130, "Batch interrupted. Rerun the same command to resume.\n")
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, ImportError) as error:
        parser.exit(1, f"Road batch failed: {error}\n")


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    main()
