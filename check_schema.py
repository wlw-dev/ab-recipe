"""离线检查结构定义、原始示例和应由 Schema 拒绝的反例。"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml
from jsonschema import Draft202012Validator

from ab_recipe import Recipe, parse
from capability import Catalog

ROOT = Path(__file__).resolve().parent


def main():
    schema = json.loads((ROOT / "schema-v2.json").read_text())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    sources = {p.stem: p for p in sorted((ROOT / "examples/v2").glob("*.abr"))}
    legacy = ROOT / "fixtures/legacy-compressor.abr"
    for path in [*sources.values(), legacy]:
        # 在填入缺省表和转换步骤引用之前校验文件头。
        validator.validate(parse(path)[0])
    catalog = Catalog(Recipe(p) for p in sources.values())
    Catalog([Recipe(legacy), catalog.index["ffmpeg"]])
    cases = json.loads((ROOT / "fixtures/structure.json").read_text())
    with TemporaryDirectory() as temp:
        path = Path(temp) / "invalid.abr"
        for name, old, new in cases:
            raw = sources[name].read_text()
            if old not in raw:
                raise ValueError(f"{name} 找不到 {old}")
            path.write_text(raw.replace(old, new, 1))
            # 反例包括未知版本，直接读取本地构造的头，避免参考解析器提前拒绝。
            header = path.read_text().split("---\n", 2)[1]
            if validator.is_valid(yaml.safe_load(header)):
                raise ValueError(f"Schema 未拒绝 {name} 的 {new}")
            try:
                Recipe(path)
            except ValueError:
                continue
            raise ValueError(f"参考实现未拒绝 {name} 的 {new}")
    print(f"Draft 2020-12 校验通过，{len(sources) + 1} 份描述，{len(cases)} 个结构反例")


if __name__ == "__main__":
    main()
