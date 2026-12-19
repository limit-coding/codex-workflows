"""Apply exact nonoverlapping UTF-8 prose edits to a fresh file, keeping the source intact."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def edit(text, changes):
    if not isinstance(changes, list) or not changes:
        raise ValueError("需要非空的改动列表")
    spans = []
    for item in changes:
        if not isinstance(item, dict) or set(item) != {"before", "after"}:
            raise ValueError("每项需要 before 与 after")
        old, new = item["before"], item["after"]
        if not isinstance(old, str) or not old or not isinstance(new, str) or old == new:
            raise ValueError("请提供不同的原文和替换文本")
        start = text.find(old)
        if start < 0 or text.find(old, start + 1) != -1:
            raise ValueError("原文缺失或不唯一，请重新读取并补充上下文")
        spans.append((start, start + len(old), new))
    output, cursor = [], 0
    for start, end, new in sorted(spans):
        if start < cursor:
            raise ValueError("改动范围重叠")
        output.extend((text[cursor:start], new))
        cursor = end
    output.append(text[cursor:])
    return "".join(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--base", help="SHA-256 of the version you read")
    args = parser.parse_args()
    if not args.source.is_file():
        raise ValueError("请输入现有正文文件")
    data = args.source.read_bytes()
    if args.output is None:
        print(digest(data))
        return
    if args.base != digest(data):
        raise ValueError("底稿摘要不符，请重读最新手改版")
    result = edit(data.decode("utf-8"), json.load(sys.stdin)).encode("utf-8")
    if result == data or not result.strip():
        raise ValueError("拒绝空稿或无变化的改稿")
    with tempfile.TemporaryDirectory(dir=args.output.parent) as temp:
        path = Path(temp) / "candidate"
        path.write_bytes(result)
        path.chmod(0o600)
        if args.source.read_bytes() != data:
            raise ValueError("写作期间底稿变化，请重读")
        os.link(path, args.output)
    print(json.dumps({"file": str(args.output), "sha256": digest(result)}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as err:
        sys.exit(f"revise: {err}")
