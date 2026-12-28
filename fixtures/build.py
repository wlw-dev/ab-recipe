"""生成独立检出 Core 时也可运行的共享测试数据。"""

import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sources = {p.stem: p.read_text() for p in sorted((root / "examples/v2").glob("*.abm"))}
sources["legacy"] = (root / "examples/top.abm").read_text()
out = {
    "sources": sources,
    "old": (root / "fixtures/legacy-compressor.abm").read_text(),
    "invalid": json.loads((root / "fixtures/cases.json").read_text()),
}
(root.parent / "ab-core/tests/cases.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=2) + "\n"
)
