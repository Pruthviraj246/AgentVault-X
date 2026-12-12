import secrets

from dotenv import dotenv_values, set_key

from agentvault.config import ROOT, Settings
from agentvault.db import Store


def initialize():
    env = ROOT / ".env"
    if not env.exists():
        with env.open("x", encoding="utf-8") as out:
            out.write(
                (ROOT / ".env.example")
                .read_text()
                .replace(
                    "AGENTVAULT_ADMIN_TOKEN=",
                    "AGENTVAULT_ADMIN_TOKEN=" + secrets.token_urlsafe(36),
                )
            )
    elif not dotenv_values(env).get("AGENTVAULT_ADMIN_TOKEN"):
        set_key(str(env), "AGENTVAULT_ADMIN_TOKEN", secrets.token_urlsafe(36))
    s = Settings()
    Store(s.path).init(s)
    print(
        "Database ready. Read the administrator token privately in your local .env file."
    )


if __name__ == "__main__":
    initialize()
