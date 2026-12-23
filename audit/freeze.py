"""Print the independently computed release witness. Never write/update reference implicitly."""
import argparse
import json
import sqlite3
import tempfile
from pathlib import Path
from .source_oracle import evidence

def from_official(raw):
    with tempfile.TemporaryDirectory(prefix="olist-verification-") as scratch:
        with sqlite3.connect(str(Path(scratch)/'oracle.sqlite')) as db:
            return evidence(raw,db)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--raw',type=Path,required=True)
    options=parser.parse_args()
    print(json.dumps(from_official(options.raw),ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False))
