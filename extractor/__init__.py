import aiohttp
import singer
import json

from .internal.main import do_sync, main_impl
from .utility import RateLimiter, row_counts, get_access_token

logger = singer.get_logger()

REQUIRED_CONFIG_KEYS = ["elmo_client_id", "elmo_client_secret"]


async def run_async(config, state, catalog):
    token = get_access_token(config)
    auth_headers = {"Authorization": f"Bearer {token}"}
    # Default is 300s, which is excessive
    timeout = aiohttp.ClientTimeout(total=30)
    async with aiohttp.ClientSession(headers=auth_headers, timeout=timeout) as session:
        session = RateLimiter(session)
        await do_sync(session, state, catalog, config)

    logger.info(
        f"Number of rows synced per resource (before deduplication by primary key, handled by the loader/DB): {json.dumps(row_counts)}"
    )


def main():
    main_impl(REQUIRED_CONFIG_KEYS, run_async)


if __name__ == "__main__":
    main()
