"""Temporary opt-in fee route and SQL timings; never log SQL or values."""
import logging
import os
from functools import wraps
from time import perf_counter

from sqlalchemy import event

logger = logging.getLogger("schoolix.fee_timing")


def measure_fee_route(func):
    @wraps(func)
    def wrapped(*args, **kwargs):
        if os.getenv("SCHOOLIX_FEE_TIMING") != "1":
            return func(*args, **kwargs)
        db = kwargs["db"]
        connection = db.connection()
        started = perf_counter()
        samples = []

        def before(_conn, _cursor, _statement, _parameters, context, _executemany):
            context._schoolix_fee_started = perf_counter()

        def after(_conn, _cursor, _statement, _parameters, context, _executemany):
            start = getattr(context, "_schoolix_fee_started", None)
            if start is not None:
                samples.append((perf_counter() - start) * 1000)

        event.listen(connection, "before_cursor_execute", before)
        event.listen(connection, "after_cursor_execute", after)
        try:
            return func(*args, **kwargs)
        finally:
            event.remove(connection, "before_cursor_execute", before)
            event.remove(connection, "after_cursor_execute", after)
            for number, elapsed in enumerate(samples, 1):
                logger.warning("fee_sql route=%s query=%d duration_ms=%.2f", func.__name__, number, elapsed)
            logger.warning("fee_route route=%s duration_ms=%.2f query_count=%d", func.__name__, (perf_counter() - started) * 1000, len(samples))

    return wrapped
