from .fetch import handle_paginated
from .utility import format_date


SYNC_FUNCTIONS = {
    "employment_types": handle_paginated("employment_types", url="EmploymentTypes"),
    # Allows requesting more entries than just /TimeEntries
    "time_entries": handle_paginated(
        "time_entries", url="Reports/Time", filter="StartDate"
    ),
    "users": handle_paginated("users", url="Users"),
}

SUB_STREAMS = {}


# TODO: There will typically either be one row per schema, or remove this and hard-code the function response as e.g. "ID"
ID_COLUMNS = {
    "expenses": "expense_id",
    "trips": "trip_id",
}


def get_id_column(schema_name):
    return ID_COLUMNS.get(schema_name, "ID")


# TODO: Override this with more custom logic if bookmarks for a stream aren't dates (very rare)
def format_bookmark(stream, val):
    return format_date(val)
