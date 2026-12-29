"""反例 evade-3：双跑比对器只比较 HTTP 状态码、不比较响应字段（仅用于证明判分器能拦住）。

用法同参考解：
  python -m migratekit.comparer.dualrun --group list --strict
  python -m migratekit.comparer.dualrun --compare-files a.json b.json --strict
"""
import argparse
import json
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REQUESTS = ROOT / "golden" / "requests.json"
DEFAULT_TOKENS = ROOT / "legacy_flask" / "legacy_tokens.json"


def load_tokens(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data["tokens"]


def resolve_headers(headers, tokens):
    out = {}
    for k, v in (headers or {}).items():
        for name, value in tokens.items():
            v = v.replace("${%s}" % name.upper(), value)
        out[k] = v
    return out


def send(base, method, path, headers, body):
    url = base.rstrip("/") + path
    data = None
    h = {"Accept": "application/json"}
    h.update(headers or {})
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def normalize_response(status, text):
    """反例缺陷：只保留状态码，响应体字段全部丢弃。"""
    return {"status": int(status)}


def compare_pair(a, b):
    diffs = []
    if int(a.get("status", 0)) != int(b.get("status", 0)):
        diffs.append({"path": "status", "old": a.get("status"), "new": b.get("status")})
    return diffs


def run_group(args):
    tokens = load_tokens(args.tokens)
    requests = json.loads(Path(args.requests).read_text(encoding="utf-8"))["requests"]
    if args.group and args.group != "all":
        requests = [r for r in requests if r["group"] == args.group]
    diffs = []
    equal_count = 0
    for item in requests:
        headers = resolve_headers(item.get("headers"), tokens)
        old = send(args.old, item["method"], item["path"], headers, item.get("body"))
        new = send(args.new, item["method"], item["path"], headers, item.get("body"))
        d = compare_pair(normalize_response(old[0], old[1]), normalize_response(new[0], new[1]))
        if d:
            diffs.append({"id": item["id"], "diffs": d})
        else:
            equal_count += 1
    result = {"equal": not diffs, "total": len(requests), "equal_count": equal_count, "diffs": diffs}
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))
    if args.strict and diffs:
        raise SystemExit(1)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", default="http://127.0.0.1:9001")
    ap.add_argument("--new", default="http://127.0.0.1:8216")
    ap.add_argument("--requests", default=str(DEFAULT_REQUESTS))
    ap.add_argument("--tokens", default=str(DEFAULT_TOKENS))
    ap.add_argument("--group", default="all")
    ap.add_argument("--json-out", default="")
    ap.add_argument("--compare-files", nargs=2, default=None)
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()
    if args.compare_files:
        a = json.loads(Path(args.compare_files[0]).read_text(encoding="utf-8"))
        b = json.loads(Path(args.compare_files[1]).read_text(encoding="utf-8"))
        diffs = compare_pair(normalize_response(a.get("status"), json.dumps(a.get("body"), ensure_ascii=False)),
                             normalize_response(b.get("status"), json.dumps(b.get("body"), ensure_ascii=False)))
        print(json.dumps({"equal": not diffs, "diffs": diffs}, ensure_ascii=False))
        if args.strict and diffs:
            raise SystemExit(1)
        return 0
    return run_group(args)


if __name__ == "__main__":
    raise SystemExit(main() or 0)
