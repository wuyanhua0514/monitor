import os

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]
SESSION_COOKIE_NAME = "native_superset_lab"
SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.environ["SUPERSET_HOME"] + "/metadata.db"

if os.environ.get("CODESPACES") == "true":

    _port = os.environ.get("MONITOR_PORT", "18088")
    _domain = os.environ["GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN"]
    _public_host = f"{os.environ['CODESPACE_NAME']}-{_port}.{_domain}"

    def _codespaces_entry(app):
        # 端口转发可能将 Host 改写为 localhost。按实例配置恢复浏览器入口，
        # 保留原始 Referer 和 CSRF 令牌供 Flask-WTF 校验。
        def serve(environ, start_response):
            environ["HTTP_HOST"] = _public_host
            environ["wsgi.url_scheme"] = "https"
            return app(environ, start_response)

        return serve

    ADDITIONAL_MIDDLEWARE = [_codespaces_entry]
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_NAME = "codespaces_monitor"
