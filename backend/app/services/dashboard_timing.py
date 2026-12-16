"""TEMPORARY opt-in dashboard timing; logs SQL durations, never SQL or parameters."""
import logging
import os
import re
from functools import wraps
from time import perf_counter

from sqlalchemy import event

logger = logging.getLogger("schoolix.dashboard_timing")


def measure_dashboard(func):
    @wraps(func)
    def wrapped(*args, **kwargs):
        if os.getenv("SCHOOLIX_DASHBOARD_TIMING") != "1":
            return func(*args, **kwargs)
        db = kwargs.get("db", args[0] if args else None)
        started = perf_counter()
        connection = db.connection()
        samples = []

        def before(_conn, _cursor, _statement, _parameters, context, _executemany):
            context._schoolix_dashboard_start = perf_counter()

        def after(_conn, _cursor, statement, _parameters, context, _executemany):
            start = getattr(context, "_schoolix_dashboard_start", None)
            if start is not None:
                # Table names only; never log SQL text or bound data.
                tables = sorted(set(re.findall(r"\b(?:FROM|JOIN)\s+([a-z_][a-z_0-9]*)", statement, re.IGNORECASE)))
                samples.append((len(samples) + 1, ",".join(tables) or "other", (perf_counter() - start) * 1000))

        event.listen(connection, "before_cursor_execute", before)
        event.listen(connection, "after_cursor_execute", after)
        try:
            return func(*args, **kwargs)
        finally:
            event.remove(connection, "before_cursor_execute", before)
            event.remove(connection, "after_cursor_execute", after)
            total_ms = (perf_counter() - started) * 1000
            for number, tables, elapsed in samples:
                logger.warning("dashboard_sql query=%d tables=%s duration_ms=%.2f", number, tables, elapsed)
            logger.warning("dashboard_route duration_ms=%.2f query_count=%d", total_ms, len(samples))

    return wrapped
