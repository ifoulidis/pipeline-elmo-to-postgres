from .fetch import handle_paginated
from .utility import format_date


SYNC_FUNCTIONS = {
    "employees": handle_paginated("employees", url="/employees"),
}

SUB_STREAMS = {}


def get_id_column(_schema_name):
    return "id"


def format_bookmark(_stream, val):
    return format_date(val)
