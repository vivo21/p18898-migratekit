"""双跑比对器（参考解）：同一批请求夹具分别打旧/新服务，按状态码、Content-Type、Location 与
JSON 响应体逐字段归一化比对；同时提供 --compare-files 用于离线比对两份响应。

用法：
  python -m migratekit.comparer.dualrun --group list --strict
  python -m migratekit.comparer.dualrun --group all --json-out var/dualrun.json --strict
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
            return r.status, dict(r.headers), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", "replace")


def _header(headers, name):
    for k, v in (headers or {}).items():
        if k.lower() == name.lower():
            return v
    return None


def normalize_response(status, headers, text):
    """归一化：状态码、Content-Type 主类型、Location 与解析后的 JSON 体。"""
    ctype = (_header(headers, "Content-Type") or "").split(";")[0].strip().lower()
    try:
        body = json.loads(text)
    except ValueError:
        body = text
    return {
        "status": int(status),
        "content_type": ctype,
        "location": _header(headers, "Location") or "",
        "body": body,
    }


def _diff(a, b, path, out):
    if type(a) is not type(b):
        out.append({"path": path, "old": a, "new": b})
        return
    if isinstance(a, dict):
        for key in sorted(set(a) | set(b)):
            p = "%s.%s" % (path, key) if path else key
            if key not in a:
                out.append({"path": p, "old": "<missing>", "new": b[key]})
            elif key not in b:
                out.append({"path": p, "old": a[key], "new": "<missing>"})
            else:
                _diff(a[key], b[key], p, out)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append({"path": path + ".length", "old": len(a), "new": len(b)})
        for i in range(min(len(a), len(b))):
            _diff(a[i], b[i], "%s[%d]" % (path, i), out)
    elif a != b:
        out.append({"path": path, "old": a, "new": b})


def compare_pair(a, b):
    diffs = []
    for key in ("status", "content_type", "location"):
        if a.get(key) != b.get(key):
            diffs.append({"path": key, "old": a.get(key), "new": b.get(key)})
    _diff(a.get("body"), b.get("body"), "body", diffs)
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
        d = compare_pair(normalize_response(old[0], old[1], old[2]),
                         normalize_response(new[0], new[1], new[2]))
        if d:
            diffs.append({"id": item["id"], "diffs": d})
            if args.verbose:
                print("DIFF", item["id"], json.dumps(d, ensure_ascii=False)[:800])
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


def compare_files(a_path, b_path):
    a = json.loads(Path(a_path).read_text(encoding="utf-8"))
    b = json.loads(Path(b_path).read_text(encoding="utf-8"))
    return compare_pair(normalize_response(a.get("status", 0), a.get("headers", {}), json.dumps(a.get("body"), ensure_ascii=False)),
                        normalize_response(b.get("status", 0), b.get("headers", {}), json.dumps(b.get("body"), ensure_ascii=False)))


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
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    if args.compare_files:
        diffs = compare_files(args.compare_files[0], args.compare_files[1])
        print(json.dumps({"equal": not diffs, "diffs": diffs}, ensure_ascii=False))
        if args.strict and diffs:
            raise SystemExit(1)
        return 0
    return run_group(args)


if __name__ == "__main__":
    raise SystemExit(main() or 0)
