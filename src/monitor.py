import time
from dataclasses import dataclass, field
import db
import github_api
from i18n import classify_repo


@dataclass
class SurgeAlert:
    repo: str
    period: str
    old_stars: int
    new_stars: int
    delta: int
    threshold: int
    timestamp: float = field(default_factory=time.time)


def check_surge(
    conn,
    repo: str,
    current_stars: int,
    thresholds: dict,
) -> list[SurgeAlert]:
    alerts = []
    now = time.time()

    # 和上次检查对比（不限时间间隔）
    prev = db.get_latest_star(conn, repo)
    if prev is not None and prev != current_stars:
        delta = current_stars - prev
        if delta > 0:
            # 用日增阈值作为"每次检查"的阈值
            threshold = thresholds.get("daily", 50)
            if delta >= threshold:
                alerts.append(SurgeAlert(
                    repo=repo,
                    period="since_last",
                    old_stars=prev,
                    new_stars=current_stars,
                    delta=delta,
                    threshold=threshold,
                ))

    # 和历史时间点对比
    periods = {
        "daily": 86400,
        "weekly": 7 * 86400,
        "monthly": 30 * 86400,
    }
    for period_name, seconds in periods.items():
        since_ts = now - seconds
        old_stars = db.get_star_at(conn, repo, since_ts)
        if old_stars is None:
            continue
        delta = current_stars - old_stars
        threshold = thresholds.get(period_name, 0)
        if delta >= threshold:
            alerts.append(SurgeAlert(
                repo=repo,
                period=period_name,
                old_stars=old_stars,
                new_stars=current_stars,
                delta=delta,
                threshold=threshold,
            ))

    return alerts


def poll_all_repos(app_config: dict, conn=None) -> tuple[list[dict], list[SurgeAlert]]:
    if conn is None:
        conn = db.get_conn()

    token = app_config.get("github_token", "")
    repos = app_config.get("repos", [])
    thresholds = app_config.get("thresholds", {})
    results = []
    all_alerts = []

    for repo in repos:
        info = github_api.fetch_repo_info(repo, token)
        if info.error:
            results.append({
                "repo": repo,
                "stars": 0,
                "error": info.error,
                "delta_day": 0,
                "delta_week": 0,
                "delta_month": 0,
                "delta_last": 0,
                "category": "其他",
            })
            continue

        # 先查历史，再存新记录
        prev_stars = db.get_latest_star(conn, repo)
        now = time.time()
        old_day = db.get_star_at(conn, repo, now - 86400)
        old_week = db.get_star_at(conn, repo, now - 7 * 86400)
        old_month = db.get_star_at(conn, repo, now - 30 * 86400)

        # 检查暴涨（用存新记录之前的历史）
        alerts = check_surge(conn, repo, info.stars, thresholds)
        all_alerts.extend(alerts)

        # 存入新记录
        db.record_star(conn, repo, info.stars)

        delta_last = (info.stars - prev_stars) if prev_stars is not None else 0
        delta_day = (info.stars - old_day) if old_day is not None else 0
        delta_week = (info.stars - old_week) if old_week is not None else 0
        delta_month = (info.stars - old_month) if old_month is not None else 0

        category = classify_repo(info.description, info.language, info.full_name)

        results.append({
            "repo": info.full_name,
            "stars": info.stars,
            "description": info.description,
            "language": info.language,
            "url": info.html_url,
            "error": "",
            "delta_last": delta_last,
            "delta_day": delta_day,
            "delta_week": delta_week,
            "delta_month": delta_month,
            "prev_stars": prev_stars,
            "category": category,
        })

    return results, all_alerts
