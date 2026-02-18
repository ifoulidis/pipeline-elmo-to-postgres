import time
import math
import asyncio
import sys
import json
import os
import singer
from datetime import datetime
from tenacity import retry, stop_after_attempt, wait_exponential
from collections import defaultdict

from .internal import metadata
import requests

logger = singer.get_logger()

# Constants
base_url = "https://api.elmotalent.com.au"
api_url = f"{base_url}/core/v1"
auth_url = f"{base_url}/oauth/token"
page_size = 100  # Found to be the max for /employees by testing
base_format = "%Y-%m-%dT%H:%M:%S"

row_counts = defaultdict(int)


# 5 retries
# 1s to 1 min max wait
@retry(stop=stop_after_attempt(5), wait=wait_exponential(multiplier=1, max=60))
async def get_generic(session, source, url, qs=None):
    query_string = build_query_string(qs or {})
    # logger.info("### URL:", api_url + url + query_string)
    async with await session.get(
        api_url + url + query_string, raise_for_status=True
    ) as resp:
        return await resp.json()


async def get_all(session, source, url, extra_query_string=None):
    async def get_page(page_number):
        return await get_generic(
            session,
            source,
            url,
            {
                **(extra_query_string or {}),
                "page": page_number,  # not 0-indexed; page 0 throws an internal error.
                "itemsPerPage": page_size,
            },
        )

    json = await get_page(1)

    # Write out the first page's data
    for row in json["data"]:
        yield row

    number_of_pages = math.ceil(json["metadata"]["totalItems"] / page_size)

    # NOTE: We use generators to reduce memory usage, as when each page returns we can process and write out the row in `fetch.py` instead of having to hold all pages in memory at once. This doesn't matter as much for incremental syncs but when full-syncing a large pipeline, it reduces memory use significantly

    # Fetch all pages in parallel and write out their data when each page returns (ordered by first returning, not by page number)
    for page in asyncio.as_completed(
        [get_page(page_number) for page_number in range(2, number_of_pages + 1)]
    ):
        for row in (await page)["data"]:
            yield row


# 1 per second (burst limit of 10, which we shouldn't need to handle): https://developer.elmotalent.com.au/
# Adapted slightly from https://quentin.pradet.me/blog/how-do-you-rate-limit-calls-with-aiohttp.html
class RateLimiter:
    rate = 1  # requests per second

    def __init__(self, client):
        self.client = client
        self.tokens = self.rate
        self.updated_at = time.monotonic()

    async def get(self, *args, **kwargs):
        await self.wait_for_token()
        return self.client.get(*args, **kwargs)

    async def wait_for_token(self):
        while self.tokens < 1:
            self.add_new_tokens()
            await asyncio.sleep(0.1)
        self.tokens -= 1

    # It would be nice to just make this an async loop but you can't do that easily in Python, unlike Node
    def add_new_tokens(self):
        now = time.monotonic()
        time_since_update = now - self.updated_at
        new_tokens = time_since_update * self.rate
        self.tokens += new_tokens
        self.updated_at = now


def format_date(dt, format=base_format):
    return datetime.strftime(dt, format)


def parse_date(str, format=base_format):
    try:
        return datetime.strptime(str, format)
    except Exception:
        if format == base_format:
            raise
        else:
            return datetime.strptime(str, base_format)


def build_query_string(dict):
    if len(dict) == 0:
        return ""

    return "?" + "&".join([f"{k}={v}" for k, v in dict.items()])


def write_record(row, resource, schema, mdata, dt):
    with singer.Transformer() as transformer:
        rec = transformer.transform(row, schema, metadata=metadata.to_map(mdata))
    singer.write_record(resource, rec, time_extracted=dt)
    row_counts[resource] += 1


# More convenient to use but has to all be held in memory, so use write_record instead for resources with many rows
# If the rows are already in memory though, then making the transformer once is more efficient
def write_many(rows, resource, schema, mdata, dt):
    with singer.Transformer() as transformer:
        for row in rows:
            rec = transformer.transform(row, schema, metadata=metadata.to_map(mdata))
            singer.write_record(resource, rec, time_extracted=dt)
        row_counts[resource] += len(rows)


def log_record_counts():
    total_rows = sum(row_counts.values())

    output = {
        "pipeline": "Elmo",
        "client": "Livingstone",
        "total_rows": total_rows,
        "pipeline_wait_time": os.getenv("PIPELINE_INTERVAL_SECONDS", "60"),
    }

    for stream, count in row_counts.items():
        output[stream] = count

    print(json.dumps(output), file=sys.stderr)


def get_access_token(config):
    payload = {
        "grant_type": "client_credentials",
        "client_id": config["elmo_client_id"],
        "client_secret": config["elmo_client_secret"],
    }

    headers = {"Content-Type": "application/x-www-form-urlencoded"}

    response = requests.post(auth_url, headers=headers, data=payload, timeout=30)
    json_response = response.json()

    if "error" in json_response:
        error_msg = f"Elmo auth error: {json_response.get('error')}"
        if json_response.get("error_description"):
            error_msg += f" - {json_response.get('error_description')}"
        raise Exception(error_msg)

    access_token = json_response.get("access_token")
    if not access_token:
        raise Exception(f"No access_token in Elmo response: {json_response}")

    logger.info("Successfully refreshed Elmo access token")
    return access_token
