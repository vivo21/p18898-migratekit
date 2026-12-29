"""旧服务 JSON 错误处理器（404/405/500）。"""
from flask import jsonify


def register_errors(app):
    @app.errorhandler(404)
    def not_found(_exc):
        return jsonify({"error": {"code": "not_found", "message": "接口不存在"}}), 404

    @app.errorhandler(405)
    def method_not_allowed(_exc):
        return jsonify({"error": {"code": "method_not_allowed", "message": "方法不允许"}}), 405

    @app.errorhandler(500)
    def internal_error(_exc):
        return jsonify({"error": {"code": "internal_error", "message": "服务器内部错误"}}), 500
