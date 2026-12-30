"""生成独立检出 Core 时也可运行的共享测试数据。"""

import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--check", action="store_true", help="只比对 Core 已提交或待提交的用例")
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
sources = {p.stem: p.read_text() for p in sorted((root / "examples/v2").glob("*.abr"))}
sources["legacy"] = (root / "examples/top.abr").read_text()
out = {
    "sources": sources,
    "old": (root / "fixtures/legacy-compressor.abr").read_text(),
    "compat": {
        p.stem: json.loads(p.read_text())
        for p in sorted((root / "fixtures/compat").glob("*.json"))
    },
    "invalid": json.loads((root / "fixtures/cases.json").read_text()),
}
target = root.parent / "ab-core/tests/cases.json"
expected = (json.dumps(out, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
if args.check:
    if not target.is_file() or target.read_bytes() != expected:
        parser.error("共享用例未同步，请运行 python3 -B fixtures/build.py 后复查 Core 的差异")
else:
    target.write_bytes(expected)
