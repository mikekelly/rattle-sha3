"""Reads NIST CAVP .rsp files for SHA-3 and SHAKE out of the zips in testdata/nist."""

import os
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ZIPS = [os.path.join(HERE, "..", "testdata", "nist", name)
        for name in ("sha-3bytetestvectors.zip", "shakebytetestvectors.zip")]


def rsp(name):
    """Yields each record of one .rsp file as a dict, with header fields such as
    [Outputlen = 128] merged in under their names."""
    for path in ZIPS:
        with zipfile.ZipFile(path) as z:
            if name in z.namelist():
                text = z.read(name).decode()
                break
    else:
        raise FileNotFoundError(name)
    header, record = {}, {}
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("[") and "=" in line:
            key, value = line[1:-1].split("=", 1)
            header[key.strip()] = value.strip()
        elif "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            record[key.strip()] = value.strip()
        elif not line and record:
            yield {**header, **record}
            record = {}
    if record:
        yield {**header, **record}


def message(record):
    """The message bytes; a record with Len = 0 lists one placeholder byte."""
    data = bytes.fromhex(record["Msg"])
    if "Len" in record:
        return data[: int(record["Len"]) // 8]
    return data


def output(record):
    return bytes.fromhex(record.get("MD") or record["Output"])
