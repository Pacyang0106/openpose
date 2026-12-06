"""Download the original BODY_25 weights and verify their published digest."""
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def main():
    manifest = json.loads((ROOT / "models/manifest.json").read_text())
    target = ROOT / "models/pose/body_25/pose_iter_584000.caffemodel"
    if target.exists() and digest(target) == manifest["sha256"]:
        print("BODY_25 模型已存在，SHA-256 驗證通過。")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".caffemodel.part")
    print("正在下載 BODY_25 模型，約 105 MB…", flush=True)
    try:
        with urlopen(manifest["weight_mirror"], timeout=60) as response, temporary.open("wb") as output:
            for block in iter(lambda: response.read(1024 * 1024), b""):
                output.write(block)
        if digest(temporary) != manifest["sha256"]:
            raise ValueError("模型 SHA-256 不符，請重新下載。")
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    print("BODY_25 模型下載完成，SHA-256 驗證通過。")


if __name__ == "__main__":
    main()
