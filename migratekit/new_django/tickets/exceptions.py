"""JSON 错误响应与 404/500 处理器。"""
import json

from django.http import JsonResponse


def json_response(data, status=200, headers=None):
    resp = JsonResponse(data, status=status, safe=not isinstance(data, list),
                        json_dumps_params={"ensure_ascii": False, "separators": (",", ":")})
    for k, v in (headers or {}).items():
        resp[k] = v
    return resp


def err(status, code, message, fields=None):
    error = {"code": code, "message": message}
    if fields is not None:
        error["fields"] = fields
    return json_response({"error": error}, status=status)


def validation(fields):
    return err(422, "validation_error", "请求校验失败", fields)


def json_404(request, exception=None):
    return err(404, "not_found", "接口不存在")


def json_500(request):
    return err(500, "internal_error", "服务器内部错误")


def allow_methods(*methods):
    from functools import wraps

    def deco(fn):
        @wraps(fn)
        def wrapper(request, *args, **kwargs):
            if request.method not in methods:
                return err(405, "method_not_allowed", "方法不允许")
            return fn(request, *args, **kwargs)
        return wrapper
    return deco


def read_json_object(request):
    raw = request.body.decode("utf-8", "replace") if request.body else ""
    if not raw:
        return None, err(400, "bad_request", "请求体不是有效的 JSON")
    try:
        data = json.loads(raw)
    except ValueError:
        return None, err(400, "bad_request", "请求体不是有效的 JSON")
    if not isinstance(data, dict):
        return None, err(400, "bad_request", "请求体必须是 JSON 对象")
    return data, None


def bearer_token(request):
    raw = request.headers.get("Authorization", "")
    if raw.startswith("Bearer "):
        return raw[7:].strip()
    return None
