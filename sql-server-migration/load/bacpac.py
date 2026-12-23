"""Read table data from a SQL Server .bacpac file (model.xml plus native BCP files)."""
import datetime as dt
import decimal
import re
import struct
import xml.etree.ElementTree as ET
import zipfile

NS = "{http://schemas.microsoft.com/sqlserver/dac/Serialization/2012/02}"
DAY0 = dt.date(1, 1, 1).toordinal()


def rel(el, name):
    for r in el.findall(NS + "Relationship"):
        if r.get("Name") == name:
            return r
    return None


def prop(el, name, default=None):
    for p in el.findall(NS + "Property"):
        if p.get("Name") == name:
            return p.get("Value") or p.findtext(NS + "Value")
    return default


def clean(name):
    return ".".join(re.findall(r"\[([^\]]+)\]", name))


class Bacpac:
    def __init__(self, path):
        self.zip = zipfile.ZipFile(path)
        root = ET.fromstring(self.zip.read("model.xml"))
        self.tables = {}
        for el in root.iter(NS + "Element"):
            if el.get("Type") == "SqlTable":
                self.tables[clean(el.get("Name"))] = self._columns(el)
        self.files = {}
        for n in sorted(self.zip.namelist()):
            m = re.match(r"Data/([^/]+)/.*\.BCP$", n, re.I)
            if m:
                self.files.setdefault(m.group(1).replace("%20", " "), []).append(n)

    def _columns(self, table):
        out = []
        for entry in rel(table, "Columns").findall(NS + "Entry"):
            c = entry.find(NS + "Element")
            name = clean(c.get("Name")).split(".")[-1]
            if c.get("Type") != "SqlSimpleColumn":
                out.append(dict(name=name, type="computed"))
                continue
            spec = rel(c, "TypeSpecifier").find(NS + "Entry").find(NS + "Element")
            t = rel(spec, "Type").find(NS + "Entry").find(NS + "References").get("Name")
            out.append(dict(name=name, type=t.strip("[]").replace("].[", "."),
                            null=prop(c, "IsNullable", "True") == "True",
                            length=int(prop(spec, "Length", 0) or 0),
                            max=prop(spec, "IsMax", "False") == "True",
                            precision=int(prop(spec, "Precision", 0) or 0),
                            scale=int(prop(spec, "Scale", 7 if t == "[datetime2]" else 0))))
        return out

    def rows(self, table):
        cols = [c for c in self.tables[table] if c["type"] != "computed"]
        for f in self.files.get(table, []):
            buf = self.zip.read(f)
            pos = 0
            while pos < len(buf):
                row = {}
                for c in cols:
                    row[c["name"]], pos = read(buf, pos, c)
                yield row


def read(b, p, c):
    t = "nvarchar" if c["type"] == "sys.sysname" else c["type"]
    if t in ("nvarchar", "varchar", "varbinary", "nchar", "char") and not c["max"]:
        n = struct.unpack_from("<H", b, p)[0]
        p += 2
        if n == 0xFFFF:
            return None, p
        raw = b[p:p + n]
        return (raw if t == "varbinary" else raw.decode("utf-16-le" if t[0] == "n" else "cp1252")), p + n
    if c.get("max") or t in ("geography", "sys.geography"):
        n = struct.unpack_from("<Q", b, p)[0]
        p += 8
        if n == 0xFFFFFFFFFFFFFFFF:
            return None, p
        raw = b[p:p + n]
        return (raw.decode("utf-16-le") if t == "nvarchar" else raw), p + n
    size = {"int": 4, "bigint": 8, "bit": 1, "date": 3, "smallint": 2, "tinyint": 1}.get(t)
    if t in ("decimal", "numeric", "bit") or c["null"]:
        n = b[p]
        p += 1
        if n == 0xFF:
            return None, p
        size = n
    elif t == "datetime2":
        size = 6 if c["scale"] <= 2 else 7 if c["scale"] <= 4 else 8
    raw = b[p:p + size]
    p += size
    if t in ("int", "bigint", "smallint"):
        return int.from_bytes(raw, "little", signed=True), p
    if t == "tinyint":
        return raw[0], p
    if t == "bit":
        return raw[0] != 0, p
    if t == "date":
        return dt.date.fromordinal(DAY0 + int.from_bytes(raw, "little")), p
    if t == "datetime2":
        ticks = int.from_bytes(raw[:-3], "little") * 10 ** (7 - c["scale"])
        d = dt.date.fromordinal(DAY0 + int.from_bytes(raw[-3:], "little"))
        return dt.datetime.combine(d, dt.time()) + dt.timedelta(microseconds=ticks // 10), p
    if t in ("decimal", "numeric"):
        scale, sign = raw[1], raw[2]
        v = decimal.Decimal(int.from_bytes(raw[3:], "little")).scaleb(-scale)
        return (v if sign else -v), p
    raise ValueError(f"no reader for {t}")
