"""把仓库打包成 Qoder 可导入的 zip。

用法（在仓库根目录）：
    python scripts/package.py

zip 根目录即插件根目录，符合 Qoder 导入要求。版本号从
.qoder-plugin/plugin.json 读取，输出 game-score-director-<version>.zip。
"""

import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / ".qoder-plugin" / "plugin.json"

EXCLUDED_DIRS = {
    ".git",
    ".workbuddy",
    "__pycache__",
    ".pytest_cache",
    "scripts",
    ".tmp-test",
    ".tmp",
    "dist",
    "build",
}


def main() -> None:
    version = json.loads(MANIFEST.read_text(encoding="utf-8"))["version"]
    output = ROOT / f"game-score-director-{version}.zip"

    files = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        if any(part in EXCLUDED_DIRS for part in rel.parts):
            continue
        if path.suffix == ".zip":
            continue
        files.append((path, rel.as_posix()))

    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, rel in files:
            archive.write(path, rel)

    print(f"已生成 {output.name}：{len(files)} 个文件")


if __name__ == "__main__":
    main()
