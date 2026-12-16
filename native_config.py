import os
SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]
SESSION_COOKIE_NAME = "native_superset_lab"
SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.environ["SUPERSET_HOME"] + "/metadata.db"

if os.environ.get("CODESPACES") == "true":
    ENABLE_PROXY_FIX = True
    PROXY_FIX_CONFIG = {"x_for": 0, "x_proto": 1, "x_host": 0, "x_port": 0, "x_prefix": 0}
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_NAME = "codespaces_monitor"
