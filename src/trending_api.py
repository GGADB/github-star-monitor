import re
import requests
from dataclasses import dataclass, field
from bs4 import BeautifulSoup
from i18n import classify_repo

TRENDING_URL = "https://github.com/trending"


@dataclass
class TrendingRepo:
    author: str
    name: str
    url: str
    description: str
    language: str
    language_color: str
    stars: int
    forks: int
    current_period_stars: int
    avatar: str = ""
    built_by: list = field(default_factory=list)
    category: str = ""
    description_cn: str = ""


def fetch_trending(language: str = "", since: str = "daily") -> list[TrendingRepo]:
    url = TRENDING_URL
    if language:
        url += f"/{language}"
    params = {"since": since}

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "text/html",
    }

    try:
        resp = requests.get(url, params=params, headers=headers, timeout=20)
        resp.raise_for_status()
        return _parse_trending(resp.text)
    except requests.RequestException as e:
        print(f"请求失败: {e}")
        return []


def _parse_trending(html: str) -> list[TrendingRepo]:
    soup = BeautifulSoup(html, "html.parser")
    repos = []

    articles = soup.select("article.Box-row")
    for article in articles:
        try:
            h2 = article.select_one("h2 a")
            if not h2:
                continue
            href = h2.get("href", "").strip("/")
            parts = href.split("/")
            if len(parts) < 2:
                continue
            author = parts[0]
            name = parts[1]
            url = f"https://github.com/{author}/{name}"

            desc_el = article.select_one("p")
            description = desc_el.get_text(strip=True) if desc_el else ""

            lang_el = article.select_one("[itemprop='programmingLanguage']")
            language = lang_el.get_text(strip=True) if lang_el else ""

            color_span = article.select_one(".repo-language-color")
            language_color = ""
            if color_span:
                style = color_span.get("style", "")
                m = re.search(r"background-color:\s*(.+)", style)
                if m:
                    language_color = m.group(1).strip()

            stars = 0
            forks = 0
            links = article.select("a.Link--muted")
            for link in links:
                text = link.get_text(strip=True).replace(",", "")
                href = link.get("href", "")
                if "/stargazers" in href:
                    stars = _parse_int(text)
                elif "/forks" in href or "/network" in href:
                    forks = _parse_int(text)

            current_stars = 0
            star_delta_el = article.select_one("span.d-inline-block.float-sm-right")
            if star_delta_el:
                text = star_delta_el.get_text(strip=True).replace(",", "")
                m = re.search(r"([\d,]+)", text)
                if m:
                    current_stars = int(m.group(1).replace(",", ""))

            category = classify_repo(description, language, name)

            repos.append(TrendingRepo(
                author=author,
                name=name,
                url=url,
                description=description,
                language=language,
                language_color=language_color,
                stars=stars,
                forks=forks,
                current_period_stars=current_stars,
                category=category,
            ))
        except Exception:
            continue

    return repos


def _parse_int(text: str) -> int:
    text = text.replace(",", "").strip()
    m = re.search(r"(\d+)", text)
    return int(m.group(1)) if m else 0


def get_available_languages() -> list[dict]:
    url = "https://github.com/trending"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    }
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        langs = []
        for details in soup.select("details"):
            summary = details.select_one("summary")
            if not summary:
                continue
            text = summary.get_text(strip=True)
            # 匹配 "Language:Any" 但排除 "Spoken Language:Any"
            if not text.startswith("Language"):
                continue
            for a in details.select("a"):
                href = a.get("href", "")
                name = a.get_text(strip=True)
                if not href or not name:
                    continue
                # href like /trending/python?since=daily
                parts = href.strip("/").split("/")
                if len(parts) >= 2 and parts[0] == "trending":
                    param = parts[1].split("?")[0]
                    if param != "unknown":
                        langs.append({"urlParam": param, "name": name})
            break
        return langs
    except Exception:
        return []
