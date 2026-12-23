"""Turn result rows from either database into the same text, so they can be compared."""
import datetime as dt
import decimal
import hashlib
import re
import struct


def cell(v):
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, (int, float, decimal.Decimal)):
        d = decimal.Decimal(str(v))
        return format(d.normalize() if d else decimal.Decimal(0), "f")
    if isinstance(v, dt.datetime):
        return v.replace(tzinfo=None).isoformat(sep=" ", timespec="microseconds")
    if isinstance(v, dt.date):
        return v.isoformat() + " 00:00:00.000000"
    if isinstance(v, (bytes, bytearray)):
        v = bytes(v)
        if len(v) == 22 and v[:6] == b"\xe6\x10\x00\x00\x01\x0c":
            lat, lon = struct.unpack("<dd", v[6:])
            return f"POINT {lon:.6f} {lat:.6f}"
        return v.hex()
    m = re.match(r"(?:SRID=4326;)?POINT\s*\(\s*(\S+)\s+(\S+)\s*\)$", str(v))
    if m:
        return f"POINT {float(m[1]):.6f} {float(m[2]):.6f}"
    return str(v)


def digest(lines):
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()[:12]


def summary(columns, rows, skip=()):
    keep = [i for i, c in enumerate(columns) if c not in skip]
    text = [[cell(r[i]) for i in keep] for r in rows]
    return {"columns": [columns[i] for i in keep], "rows": len(rows),
            "all": digest(sorted("|".join(r) for r in text)),
            "ordered": digest(["|".join(r) for r in text]),
            "by_column": [digest(sorted(r[j] for r in text)) for j in range(len(keep))]}
