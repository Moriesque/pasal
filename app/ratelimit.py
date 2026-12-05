"""Rate limits counted from pasal.request_log in Postgres, so they survive restarts and
work across several instances. Every /ask call is logged, including failures."""
import hashlib
from dataclasses import dataclass

from . import config


@dataclass
class Verdict:
    allowed: bool
    reason: str | None
    hour_left: int
    day_left: int
    retry_after_s: int


def client_key(ip: str) -> str:
    return hashlib.sha256(f"{config.IP_HASH_SALT}:{ip}".encode()).hexdigest()[:32]


def check(conn, key: str) -> Verdict:
    row = conn.execute(
        """
        SELECT
          count(*) FILTER (WHERE client_key = %(k)s AND created_at > now() - interval '1 hour'),
          count(*) FILTER (WHERE client_key = %(k)s AND created_at > now() - interval '1 day'),
          count(*) FILTER (WHERE created_at > now() - interval '1 day'),
          extract(epoch FROM (min(created_at) FILTER (WHERE client_key = %(k)s AND created_at > now() - interval '1 hour')
                              + interval '1 hour' - now()))::int,
          extract(epoch FROM (min(created_at) FILTER (WHERE client_key = %(k)s AND created_at > now() - interval '1 day')
                              + interval '1 day' - now()))::int
        FROM pasal.request_log
        WHERE created_at > now() - interval '1 day'
        """,
        {"k": key},
    ).fetchone()
    hour, day, global_day, hour_reset, day_reset = row
    hour_left = max(0, config.LIMIT_PER_HOUR - hour)
    day_left = max(0, config.LIMIT_PER_DAY - day)
    if global_day >= config.GLOBAL_LIMIT_PER_DAY:
        return Verdict(False, "Kuota demo hari ini sudah habis untuk semua pengguna. Coba lagi besok.", hour_left, day_left, 3600)
    if day_left == 0:
        return Verdict(False, f"Batas {config.LIMIT_PER_DAY} pertanyaan per hari tercapai.", 0, 0, max(day_reset or 60, 60))
    if hour_left == 0:
        return Verdict(False, f"Batas {config.LIMIT_PER_HOUR} pertanyaan per jam tercapai.", 0, day_left, max(hour_reset or 60, 60))
    return Verdict(True, None, hour_left, day_left, 0)
