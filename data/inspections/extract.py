"""Pipe the archived NYC snapshot through this filter. No street addresses are persisted."""
import csv
import gzip
import hashlib
import io
import json
import sys
from collections import Counter
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
SOURCE = "https://huggingface.co/buckets/rats-fyi/rats-nyc/resolve/data/raw/p937-wjvj/2026-04-21/p937-wjvj.csv"


def generate(stream):
    digest = hashlib.sha256()
    counts = Counter()
    def read_lines():
        for row in gzip.GzipFile(fileobj=stream):
            digest.update(row)
            yield row.decode("utf8")
    reader = csv.reader(read_lines())
    cols = next(reader)
    wanted = ["INSPECTION_TYPE","JOB_TICKET_OR_WORK_ORDER_ID","JOB_ID","BBL","INSPECTION_DATE","RESULT","APPROVED_DATE"]
    assert [cols[i] for i in (0,1,2,4,16,17,18)] == wanted and cols[5]=="BORO_CODE"
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(wanted)
    for row in reader:
        if len(row) != len(cols) or row[5] != "1" or row[16][6:10] not in {"2022","2023","2024","2025"}:
            continue
        counts[row[0],row[17]] += 1
        writer.writerow([row[i] for i in (0,1,2,4,16,17,18)])
    print(counts, flush=True)
    data = output.getvalue().encode()
    target = FOLDER / "manhattan.csv.gz"
    meta = {"archive":SOURCE,"uncompressed_sha256":digest.hexdigest(),"rows":sum(counts.values()),
            "filtered_sha256":hashlib.sha256(data).hexdigest()}
    if target.exists():
        if gzip.decompress(target.read_bytes()) != data or json.loads((FOLDER/"source.json").read_text()) != meta:
            raise ValueError("Source or extraction drift")
    else:
        if len(data) < 10000:
            raise ValueError("Missing source")
        target.write_bytes(gzip.compress(data,mtime=0))
        (FOLDER / "source.json").write_text(json.dumps(meta, indent=2))
    print(meta)

if __name__ == "__main__":
    generate(sys.stdin.buffer)
