"""
Timezone utilities for Singapore Time (SGT, UTC+8)
"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# Singapore timezone
SGT = ZoneInfo("Asia/Singapore")

def now_sgt():
    """Get current datetime in Singapore timezone (timezone-aware)"""
    return datetime.now(SGT)

def now_sgt_naive():
    """Get current datetime in Singapore timezone as naive datetime (for JWT)"""
    return datetime.now(SGT).replace(tzinfo=None)

def now_sgt_iso():
    """Get current datetime in Singapore timezone as ISO string"""
    return now_sgt().isoformat()

def to_sgt(dt):
    """Convert datetime to Singapore timezone"""
    if dt.tzinfo is None:
        # If naive datetime, assume it's UTC
        dt = dt.replace(tzinfo=ZoneInfo("UTC"))
    return dt.astimezone(SGT)

def parse_iso_to_sgt(iso_string):
    """Parse ISO string and convert to Singapore timezone"""
    dt = datetime.fromisoformat(iso_string.replace('Z', '+00:00'))
    return to_sgt(dt)
