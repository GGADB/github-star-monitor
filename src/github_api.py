import requests
from dataclasses import dataclass

API_BASE = "https://api.github.com"


@dataclass
class RepoInfo:
    full_name: str
    stars: int
    description: str
    language: str
    html_url: str
    error: str = ""


def get_headers(token: str = "") -> dict:
    h = {"Accept": "application/vnd.github+json"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def fetch_repo_info(repo: str, token: str = "") -> RepoInfo:
    url = f"{API_BASE}/repos/{repo}"
    try:
        resp = requests.get(url, headers=get_headers(token), timeout=15)
        if resp.status_code == 404:
            return RepoInfo(repo, 0, "", "", "", f"仓库不存在: {repo}")
        if resp.status_code == 403:
            return RepoInfo(repo, 0, "", "", "", "API 限流，请配置 GitHub Token 或稍后再试")
        resp.raise_for_status()
        d = resp.json()
        return RepoInfo(
            full_name=d["full_name"],
            stars=d["stargazers_count"],
            description=d.get("description") or "",
            language=d.get("language") or "",
            html_url=d["html_url"],
        )
    except requests.RequestException as e:
        return RepoInfo(repo, 0, "", "", "", f"请求失败: {e}")


def check_rate_limit(token: str = "") -> dict:
    url = f"{API_BASE}/rate_limit"
    try:
        resp = requests.get(url, headers=get_headers(token), timeout=10)
        resp.raise_for_status()
        return resp.json()["resources"]["core"]
    except Exception:
        return {"remaining": -1, "limit": 60, "reset": 0}
