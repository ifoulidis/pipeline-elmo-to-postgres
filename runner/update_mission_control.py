from typing import Literal
import uuid
import requests
import singer

logger = singer.get_logger()

RunStatusType = Literal["SUCCESS", "FAIL", "RUNNING"]


def generate_run_id():
    return uuid.uuid4()


# Update mission control when a run starts or finishes
def update_mission_control(
    config,
    status: RunStatusType,
    run_token: uuid.UUID,
    time_began,
    time_ended=None,
    error_message=None,
    wait_between_runs=None,
):
    url = config["mission_control_endpoint"]

    headers = {
        "Content-Type": "application/json",
        "api-key": config["mission_control_api_key"],
    }

    # Strip out key-value pairs that have None
    payload = {
        k: v
        for k, v in {
            "runToken": str(run_token),
            "serviceId": config["mission_control_service_id"],
            "timeBegan": time_began.isoformat(timespec="milliseconds")
            if time_began
            else time_began,
            "timeEnded": time_ended.isoformat(timespec="milliseconds")
            if time_ended
            else time_ended,
            "runStatus": status,
            "errorMessage": error_message,
            "waitBetweenRuns": wait_between_runs,
        }.items()
        if v is not None
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=5,
        )
        json = response.json()

        assert json["result"]["data"]["success"]
        logger.info(f"Successfully updated Mission Control with status {status}")
    except Exception as e:
        # ignore any failure; pipeline is more important than updating mission control
        # we can raise the alarm in mission control if the pipeline hasn't send a heartbeat in too long
        print(f"Mission Control update failed, ignoring: {e}")
