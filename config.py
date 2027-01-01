# config.py
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

# Add up to 7 images between the brackets, one per line, in quotes, with a comma.
# Use direct image links (ending in .jpg or .png) or Telegram file_ids.
# Example:  "https://example.com/photo1.jpg",
# If the list is empty, assets/banner.jpg is used.
IMAGES = [
    "https://i.ibb.co/B27H1VqV/a2840c18-f50b-4d9c-82b3-5cab97907f95.jpg",
    "https://i.ibb.co/YvKK6cm/eb84494d-73ed-4785-921a-372570972b5f.jpg",
    "https://i.ibb.co/YBmzj3Gf/c6aa469b-60ef-4c5c-af4c-19d6168bd76f.jpg",
    
]
MAX_IMAGES = 7


@dataclass(frozen=True)
class Config:
    bot_token: str
    owner_id: int
    mongo_uri: str
    db_name: str
    update_channel_url: str
    images: tuple
    db_limit_mb: int
    port: int


def load_config() -> Config:
    missing = [n for n in ("BOT_TOKEN", "OWNER_ID", "MONGO_URI") if not os.getenv(n)]
    if missing:
        raise RuntimeError(f"Missing environment variables: {', '.join(missing)}")
    images = tuple(item.strip() for item in IMAGES if item.strip())
    if len(images) > MAX_IMAGES:
        raise RuntimeError(f"IMAGES in config.py allows at most {MAX_IMAGES} images.")
    url = os.getenv("UPDATE_CHANNEL_URL", "").strip()
    if url and not url.startswith("https://t.me/"):
        raise RuntimeError("UPDATE_CHANNEL_URL must start with https://t.me/")
    return Config(
        bot_token=os.environ["BOT_TOKEN"].strip(),
        owner_id=int(os.environ["OWNER_ID"]),
        mongo_uri=os.environ["MONGO_URI"].strip(),
        db_name=os.getenv("DB_NAME", "link_bot_v2"),
        update_channel_url=url,
        images=images,
        db_limit_mb=int(os.getenv("DB_LIMIT_MB", "512")),
        port=int(os.getenv("PORT", "10000")),
    )


config = load_config()
