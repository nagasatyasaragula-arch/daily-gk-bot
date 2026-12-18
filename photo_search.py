import requests

API = "https://commons.wikimedia.org/w/api.php"

def find_photo(query: str):
    params = {"action":"query","format":"json","generator":"search","gsrsearch":f'filetype:bitmap {query}',"gsrnamespace":6,"gsrlimit":5,"prop":"imageinfo","iiprop":"url|extmetadata","iiurlwidth":1200}
    try:
        data = requests.get(API, params=params, timeout=25, headers={"User-Agent":"DailyGKBot/1.0"}).json()
        pages = (data.get("query") or {}).get("pages") or {}
        for item in pages.values():
            info = (item.get("imageinfo") or [{}])[0]
            url = info.get("thumburl") or info.get("url")
            if not url:
                continue
            raw = requests.get(url, timeout=30, headers={"User-Agent":"DailyGKBot/1.0"})
            raw.raise_for_status()
            meta = info.get("extmetadata") or {}
            return raw.content, {"title":item.get("title"),"artist":(meta.get("Artist") or {}).get("value"),"license":(meta.get("LicenseShortName") or {}).get("value"),"description":(meta.get("ImageDescription") or {}).get("value"),"source_page":info.get("descriptionurl"),"download_url":url}
    except Exception as exc:
        print(f"Photo search warning: {exc}")
    return None, {"query":query,"note":"No usable Wikimedia image found; poster uses a plain editorial background."}
