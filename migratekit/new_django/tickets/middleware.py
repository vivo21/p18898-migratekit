"""可选的请求头中间件（基线与参考解均不强制使用）。"""


class NoCacheMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)
