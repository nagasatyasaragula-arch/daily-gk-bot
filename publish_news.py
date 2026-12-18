"""Publish the already-generated Daily GK news poster to Facebook and Instagram."""
import os
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
GRAPH_VERSION = os.getenv("META_GRAPH_VERSION", "v24.0")
BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"


def require(name):
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing GitHub secret/environment variable: {name}")
    return value


def cloudinary_upload(image_path: Path) -> str:
    cloud_name = require("CLOUDINARY_CLOUD_NAME")
    upload_preset = require("CLOUDINARY_UPLOAD_PRESET")
    endpoint = f"https://api.cloudinary.com/v1_1/{cloud_name}/image/upload"
    with image_path.open("rb") as image_file:
        response = requests.post(
            endpoint,
            data={"upload_preset": upload_preset, "folder": "daily-gk"},
            files={"file": (image_path.name, image_file, "image/png")},
            timeout=90,
        )
    response.raise_for_status()
    data = response.json()
    url = data.get("secure_url")
    if not url or not url.startswith("https://"):
        raise RuntimeError("Cloudinary did not return a public HTTPS image URL")
    return url


def publish_facebook(image_path: Path, caption: str) -> str:
    page_id = require("FB_PAGE_ID")
    token = require("META_ACCESS_TOKEN")
    endpoint = f"{BASE}/{page_id}/photos"
    with image_path.open("rb") as image_file:
        response = requests.post(
            endpoint,
            data={"caption": caption, "access_token": token},
            files={"source": (image_path.name, image_file, "image/png")},
            timeout=120,
        )
    response.raise_for_status()
    result = response.json()
    post_id = result.get("post_id") or result.get("id")
    if not post_id:
        raise RuntimeError(f"Facebook response did not include a post ID: {result}")
    print(f"Facebook publish success. Post ID: {post_id}")
    return post_id


def publish_instagram(image_url: str, caption: str) -> str:
    ig_user_id = require("IG_USER_ID")
    token = require("META_ACCESS_TOKEN")
    create_url = f"{BASE}/{ig_user_id}/media"
    response = requests.post(
        create_url,
        data={"image_url": image_url, "caption": caption, "access_token": token},
        timeout=90,
    )
    response.raise_for_status()
    creation_id = response.json().get("id")
    if not creation_id:
        raise RuntimeError(f"Instagram media creation returned no ID: {response.text}")

    # Meta processes media asynchronously. Poll until FINISHED before publishing.
    status_url = f"{BASE}/{creation_id}"
    for _ in range(18):
        status_response = requests.get(
            status_url,
            params={"fields": "status_code", "access_token": token},
            timeout=30,
        )
        status_response.raise_for_status()
        status = status_response.json().get("status_code")
        if status == "FINISHED":
            break
        if status == "ERROR":
            raise RuntimeError(f"Instagram media processing failed: {status_response.text}")
        time.sleep(5)
    else:
        raise TimeoutError("Instagram media did not finish processing in time")

    publish_response = requests.post(
        f"{BASE}/{ig_user_id}/media_publish",
        data={"creation_id": creation_id, "access_token": token},
        timeout=90,
    )
    publish_response.raise_for_status()
    media_id = publish_response.json().get("id")
    if not media_id:
        raise RuntimeError(f"Instagram publish returned no media ID: {publish_response.text}")
    print(f"Instagram publish success. Media ID: {media_id}")
    return media_id


def main():
    import json
    manifest_path = OUT / "news_manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError("News manifest is missing. Run generate_news.py first.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, list) or not manifest:
        raise ValueError("News manifest is empty; refusing to publish.")

    # Validate credentials once before the first public post.
    for key in (
        "META_ACCESS_TOKEN", "FB_PAGE_ID", "IG_USER_ID",
        "CLOUDINARY_CLOUD_NAME", "CLOUDINARY_UPLOAD_PRESET",
    ):
        require(key)

    total = len(manifest)
    print(f"Publishing {total} separate news posts to Facebook and Instagram.")
    for entry in manifest:
        index = entry.get("index")
        image_path = OUT / entry["image"]
        caption_path = OUT / entry["caption"]
        if not image_path.is_file() or image_path.stat().st_size == 0:
            raise FileNotFoundError(f"Poster for news item {index} is missing: {image_path}")
        if not caption_path.is_file():
            raise FileNotFoundError(f"Caption for news item {index} is missing: {caption_path}")
        caption = caption_path.read_text(encoding="utf-8").strip()
        if not caption:
            raise ValueError(f"Caption for news item {index} is empty; refusing to publish.")

        print(f"\n--- Publishing news {index}/{total}: {entry.get('title', '')} ---")
        image_url = cloudinary_upload(image_path)
        print("Image uploaded to public HTTPS hosting.")
        # Each story is a distinct Facebook photo post and Instagram feed post.
        # If a later platform/story fails, inspect already-published posts before rerunning.
        publish_facebook(image_path, caption)
        publish_instagram(image_url, caption)
        print(f"SUCCESS: News item {index}/{total} published to Facebook and Instagram.")

    print(f"SUCCESS: All {total} separate news items published to Facebook and Instagram.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Publishing failed: {exc}", file=sys.stderr)
        raise
