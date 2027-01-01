from contextlib import suppress

import httpx2


class _ClientHolder:

    def __init__(self):
        self._client = None

    def init(self):
        self._client = httpx2.Client(
            timeout=httpx2.Timeout(
                connect=5.0,
                read=300.0,
                write=5.0,
                pool=5.0
            ),
            limits=httpx2.Limits(
                max_connections=5,
                keepalive_expiry=None,
            ),
            verify=False,
        )

    def get_client(self):
        if self._client is None:
            raise RuntimeError('HTTP client not initialized')
        return self._client

    def close(self):
        if self._client is not None:
            with suppress(Exception):
                self._client.close()
            self._client = None


httpx = _ClientHolder()
