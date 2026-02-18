import singer
from datetime import timedelta

from .utility import (
    get_all,
    parse_date,
    format_date,
    write_record,
    write_many,
)

logger = singer.get_logger()


def handle_paginated(resource, url="", func=None, filter=None):
    if not url:
        url = resource

    async def get(session, schemas, state, mdata, config):
        logger.info(f"Syncing stream: {resource}")

        extraction_time = singer.utils.now()
        schema = schemas[resource]
        # TODO: will need a more sophisticated approach if there are multiple substreams for a given stream, etc. This is a starting point
        line_items_key = f"{resource}_lines"
        has_line_items = line_items_key in schemas

        query_string = {}
        bookmark = state.get(resource)
        if filter and bookmark:
            # TODO: implementation note
            # Only subtract days with `timedelta` when it's a date filter (not a timestamp filter). The subtraction is to address potential timezone issues when using dates only
            # When the API filters by timestamps in UTC, just take the bookmark as-is instead of subtracting time
            start_date = parse_date(bookmark) - timedelta(days=2)
            query_string[filter] = format_date(start_date, "%Y-%m-%d")

        async for row in get_all(
            session, resource, url, extra_query_string=query_string
        ):
            # TODO: optional transform function
            if func:
                row = func(row)

            # TODO: update the below points; it's a placeholder for a starter project, so update to use actual dictionary keys, parent item ID name, etc
            if has_line_items:
                for li in row["lines"]:
                    li["parent_id"] = row["id"]

                    write_record(
                        li,
                        resource,
                        schemas[line_items_key],
                        mdata,
                        extraction_time,
                    )

            write_record(row, resource, schema, mdata, extraction_time)
        return [(resource, extraction_time)]

    return get
