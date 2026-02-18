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
            row["ird_number"] = row["witholdingDetails"]["withholdingDetailsNZ"][
                "irdNumber"
            ]

            write_record(row, resource, schema, mdata, extraction_time)
        return [(resource, extraction_time)]

    return get
