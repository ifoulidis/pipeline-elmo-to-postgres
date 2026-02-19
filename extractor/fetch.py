import singer
from .utility import (
    get_all,
    write_record,
)

logger = singer.get_logger()


def handle_paginated(resource, url=""):
    if not url:
        url = resource

    # Note: there is no date/datetime filtering for Elmo endpoints, from what I can see
    async def get(session, schemas, _state, mdata, _config):
        logger.info(f"Syncing stream: {resource}")

        extraction_time = singer.utils.now()
        schema = schemas[resource]

        async for row in get_all(session, resource, url):
            row["id"] = row[
                "userUuid"
            ]  # there is no employeeId; the id is the same as that of the corresponding user
            row["ird_number"] = (
                (
                    row.get("withholdingDetails") or {}
                )  # guard against the value actually being None (or Python doesn't replace it with {} if the key exists, even with a value of None)
                .get("withholdingDetailsNZ")
                or {}
            ).get("irdNumber")

            if not row["ird_number"]:
                # TODO: replace with assertion error once the data is clean (all having ird numbers)
                logger.warning(
                    f"An employee has a missing IRD number. userUuid: {row['userUuid']}"
                )
                continue
                # raise AssertionError(
                #     f"An employee has a missing IRD number! userUuid: {row['id']}f"
                # )

            write_record(row, resource, schema, mdata, extraction_time)
        return [(resource, extraction_time)]

    return get
