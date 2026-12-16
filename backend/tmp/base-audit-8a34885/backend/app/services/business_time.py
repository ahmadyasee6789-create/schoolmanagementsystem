"""Dates used for school financial operations."""
from datetime import datetime
from zoneinfo import ZoneInfo


def business_today():
    return datetime.now(ZoneInfo("Asia/Karachi")).date()
