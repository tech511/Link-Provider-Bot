# config.py
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Config:
    bot_token: str
    owner_id: int
    mongo_uri: str
    db_name: str
    update_channel_url: str
    start_image: str
    db_limit_mb: int
    port: int


def load_config() -> Config:
    missing = [n for n in ("BOT_TOKEN", "OWNER_ID", "MONGO_URI") if not os.getenv(n)]
    if missing:
        raise RuntimeError(f"Missing environment variables: {', '.join(missing)}")
    url = os.getenv("UPDATE_CHANNEL_URL", "").strip()
    if url and not url.startswith("https://t.me/"):
        raise RuntimeError("UPDATE_CHANNEL_URL must start with https://t.me/")
    return Config(
        bot_token=os.environ["BOT_TOKEN"].strip(),
        owner_id=int(os.environ["OWNER_ID"]),
        mongo_uri=os.environ["MONGO_URI"].strip(),
        db_name=os.getenv("DB_NAME", "link_bot_v2"),
        update_channel_url=url,
        start_image=os.getenv("START_IMAGE", "").strip(),
        db_limit_mb=int(os.getenv("DB_LIMIT_MB", "512")),
        port=int(os.getenv("PORT", "10000")),
    )


config = load_config()
