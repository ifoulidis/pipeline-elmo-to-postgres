import os
import time
import yaml
import json
import argparse
import subprocess
from dotenv import load_dotenv
from tenacity import retry, stop_after_attempt, wait_exponential
from .update_mission_control import generate_run_id, update_mission_control
import singer
from datetime import datetime, timezone

logger = singer.get_logger()
load_dotenv()

# TODO: update this system name (the data will get loaded into a schema based on it)
system = "clicktime"
temp_files_path = os.path.join(
    os.path.abspath(os.getenv("DISK_STORAGE_PATH")), "temp_files"
)


# Read pipeline config
with open("config.yml") as file:
    pipelines_config = yaml.safe_load(file)
    extractor_settings = pipelines_config["extractor"]


parser = argparse.ArgumentParser(description="Data pipeline packager")
parser.add_argument(
    "--full_sync",
    dest="full_sync",
    action="store_true",
    default=False,
    help="if this flag is set then will run without state bookmarks (which means a full sync)",
)
parser.add_argument(
    "--once",
    dest="once",
    action="store_true",
    default=False,
    help="if this flag is set then will run once instead of waiting and running again",
)
parser.add_argument(
    "-t",
    "--tables",
    dest="tables",
    type=lambda t: t.split(","),
    help="select tables to sync; overrides selection in config.yml if provided. Note that this is case-sensitive (see tap documentation for which tables are available).",
)
args = parser.parse_args()


def main():
    if not os.path.exists(temp_files_path):
        os.mkdir(temp_files_path)

    while True:
        runner()

        if args.once:
            print("Finished running and not running again.")
            return
        else:
            # default to a minute
            wait_seconds = int(os.getenv("PIPELINE_INTERVAL_SECONDS", 60))
            print(
                f"Finished running, sleeping for {wait_seconds} seconds until next iteration"
            )
            time.sleep(wait_seconds)


def get_external_config():
    external_settings = next(
        e for e in pipelines_config["external"] if e["name"] == "mission-control"
    )

    config = {}
    for s in external_settings["settings"]:
        if "env" in s:
            env_value = os.getenv(s["env"])
            if env_value:
                config[s["name"]] = env_value

    return config

def runner():
    # Setup to notify Mission Control
    now = datetime.now(timezone.utc)
    unique_job_identifier = system
    config = get_external_config()
    run_token = generate_run_id()
    mission_control_args = {
        "config": config,
        "run_token": run_token,
        "time_began": now,
    }
    try:
        # Update Mission Control on sync start
        update_mission_control(**mission_control_args, status="RUNNING")
        cwd = os.getcwd()
        activate_tap = f"source {cwd}/.venv/bin/activate"

        state_file_exists = os.path.exists(
            f"{temp_files_path}/state_{unique_job_identifier}.json"
        )

        properties_file_name = f"properties_{system}.json"
        handle_tap_config(system, unique_job_identifier)
        handle_properties(activate_tap, unique_job_identifier, properties_file_name)
        handle_target_config(unique_job_identifier)

        state_string = (
            ""
            if (args.full_sync or not state_file_exists)
            else f"-s state_{unique_job_identifier}.json"
        )
        # generated_command = f"{activate_tap} && tap-{system} -c config_{unique_job_identifier}.json -p {properties_file_name} {state_string}"
        generated_command = f"{activate_tap} && tap-{system} -c config_{unique_job_identifier}.json -p {properties_file_name} {state_string} | target-mssql --config mssql_{unique_job_identifier}.json"

        updated_state = run_command(generated_command)
        handle_state(unique_job_identifier, updated_state)
        # Update Mission Control on success
        update_mission_control(
            **mission_control_args,
            status="SUCCESS",
            time_ended=datetime.now(timezone.utc),
        )
    except Exception as e:
        logger.info(f"pipeline failed: {e}")
        # Update Mission Control on failure
        update_mission_control(
            **mission_control_args,
            status="FAIL",
            time_ended=datetime.now(timezone.utc),
        )
        raise


# 3 retries  
# 1s to 10 mins max wait
@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, max=600))
def run_command(command, as_json=True, show_output=True):
    # Run the pipeline. Note it throws on failure
    process = subprocess.run(
        [
            "/bin/bash",
            "-c",
            # stops the target swallowing errors from the tap
            f"set -o pipefail; {command}",
        ],
        stdout=subprocess.PIPE,
        cwd=temp_files_path,
    )
    if show_output:
        print(process.returncode)
        print(process.stderr)
        print(process.stdout)
    updated_state = process.stdout

    if as_json:
        # can write several state messages separated by a newline, and only want the last one
        output = [message for message in updated_state.decode().split("\n") if message]
        updated_state = json.loads(output[-1]) if output else {}

    assert process.returncode == 0
    return updated_state


def handle_tap_config(pipeline, unique_job_identifier):
    config = extractor_settings.get("config", {})

    for s in extractor_settings.get("settings", []):
        if "env" in s:
            env_value = os.getenv(s["env"])
            if env_value:
                config[s["name"]] = env_value

    with open(f"{temp_files_path}/config_{unique_job_identifier}.json", "w") as f:
        json.dump(config, f)


def handle_properties(activate_tap, unique_job_identifier, properties_file_name):
    properties_command = f"{activate_tap} && tap-extractor -c config_{unique_job_identifier}.json --discover"
    properties_raw = run_command(properties_command, as_json=False, show_output=False)
    properties = json.loads(properties_raw.decode())

    if "select" not in extractor_settings and not args.tables:
        for s in properties["streams"]:
            s["schema"]["selected"] = True
    else:
        # Ensure that all selected streams are valid (better to fail immediately than to ignore invalid values)
        available_streams = set(s["stream"] for s in properties["streams"])
        selected_streams = args.tables or extractor_settings["select"]

        invalid_streams = ",".join(
            s for s in selected_streams if s not in available_streams
        )
        if invalid_streams:
            raise f"Selected invalid stream/s that the extractor doesn't have schemas for: {invalid_streams}"

        selected = set(selected_streams)
        for s in properties["streams"]:
            if s["stream"] in selected:
                s["schema"]["selected"] = True

    with open(f"{temp_files_path}/{properties_file_name}", "w") as f:
        json.dump(properties, f)


def handle_target_config(unique_job_identifier):
    target_settings = pipelines_config["loader"]
    config = target_settings["config"]
    config["default_target_schema"] = unique_job_identifier

    for s in target_settings["settings"]:
        if "env" in s:
            env_value = os.getenv(s["env"])
            if env_value:
                config[s["name"]] = env_value

    with open(f"{temp_files_path}/postgres_{unique_job_identifier}.json", "w") as f:
        json.dump(config, f)


def handle_state(unique_job_identifier, updated_state):
    existing_state = {}
    state_file_path = f"{temp_files_path}/state_{unique_job_identifier}.json"
    if os.path.exists(state_file_path):
        with open(state_file_path) as f:
            existing_state = json.load(f)

    state = {
        **existing_state,
        **{"value": {**existing_state.get("value", {}), **updated_state}},
    }

    with open(state_file_path, "w") as f:
        json.dump(state, f)


if __name__ == "__main__":
    main()
