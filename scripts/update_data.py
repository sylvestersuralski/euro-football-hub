#!/usr/bin/env python3
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "football.json"
API_ROOT = "https://v3.football.api-sports.io"
EUROPE_CODES = {
    "AL", "AD", "AM", "AT", "AZ", "BY", "BE", "BA", "BG", "HR", "CY", "CZ",
    "DK", "EE", "FO", "FI", "FR", "GE", "DE", "GI", "GR", "HU", "IS", "IE",
    "IL", "IT", "KZ", "XK", "LV", "LI", "LT", "LU", "MT", "MD", "MC", "ME",
    "NL", "MK", "NO", "PL", "PT", "RO", "RU", "SM", "RS", "SK", "SI", "ES",
    "SE", "CH", "TR", "UA", "GB", "VA"
}
PREFERRED_LEAGUE_IDS = {39, 140, 78, 135, 61, 88, 94, 144, 179, 203, 197, 40, 136, 79, 62}
LOCAL_API_BUDGET = int(os.environ.get("FOOTBALL_API_DAILY_BUDGET", "90"))
STANDINGS_BUDGET = max(1, LOCAL_API_BUDGET - 21)
REQUEST_DELAY_SECONDS = float(os.environ.get("FOOTBALL_API_REQUEST_DELAY", "6.2"))


class ProviderError(RuntimeError):
    pass


class ApiClient:
    def __init__(self, api_key):
        self.api_key = api_key
        self.requests = 0
        self.remaining = None

    def get(self, endpoint, params):
        url = f"{API_ROOT}/{endpoint}?{urlencode(params)}"
        request = Request(url, headers={"x-apisports-key": self.api_key, "User-Agent": "Touchline-data-refresh/1.0"})
        self.requests += 1
        try:
            with urlopen(request, timeout=30) as response:
                body = json.loads(response.read().decode("utf-8"))
                self.remaining = response.headers.get("x-ratelimit-requests-remaining", self.remaining)
        except HTTPError as error:
            details = error.read().decode("utf-8", "replace")[:300]
            raise ProviderError(f"Provider returned HTTP {error.code}: {details}") from error
        except (URLError, TimeoutError) as error:
            raise ProviderError(f"Could not reach the football data provider: {error}") from error
        except json.JSONDecodeError as error:
            raise ProviderError("The football data provider returned invalid JSON.") from error
        errors = body.get("errors")
        if errors:
            raise ProviderError(f"Provider rejected the request: {errors}")
        return body.get("response", [])


def normalize_standings(league_result):
    rows = []
    for group in league_result.get("standings") or []:
        for item in group:
            team = item.get("team") or {}
            all_stats = item.get("all") or {}
            goals = all_stats.get("goals") or {}
            rows.append({
                "rank": item.get("rank"),
                "team_id": team.get("id"),
                "team": team.get("name", "Unknown club"),
                "logo": team.get("logo"),
                "played": all_stats.get("played"),
                "wins": all_stats.get("win"),
                "draws": all_stats.get("draw"),
                "losses": all_stats.get("lose"),
                "goals_for": goals.get("for"),
                "goals_against": goals.get("against"),
                "goal_difference": item.get("goalsDiff"),
                "points": item.get("points"),
                "form": item.get("form") or ""
            })
    return rows


def normalize_player(item, league):
    player = item.get("player") or {}
    statistics = (item.get("statistics") or [{}])[0]
    team = statistics.get("team") or {}
    games = statistics.get("games") or {}
    goals = statistics.get("goals") or {}
    return {
        "id": player.get("id"),
        "name": player.get("name", "Unknown player"),
        "photo": player.get("photo"),
        "team": team.get("name", "Unknown club"),
        "league": league,
        "appearances": games.get("appearences"),
        "goals": goals.get("total") or 0,
        "assists": goals.get("assists") or 0,
        "rating": games.get("rating")
    }


def choose_current_season(seasons):
    current = [season for season in seasons if season.get("current")]
    if current:
        return current[-1].get("year")
    years = [season.get("year") for season in seasons if season.get("year")]
    return max(years) if years else None


def league_priority(item):
    preferred = 0 if item.get("id") in PREFERRED_LEAGUE_IDS else 1
    return (preferred, item.get("country", ""), item.get("name", ""))


def fetch_league_payload(client, league, season):
    response = client.get("standings", {"league": league["id"], "season": season})
    if not response:
        return []
    return normalize_standings((response[0].get("league") or {}))


def fetch_top_players(client, league_id, season, league_name, endpoint, player_map):
    try:
        response = client.get(endpoint, {"league": league_id, "season": season})
    except ProviderError as error:
        print(f"Player stats unavailable for {league_name} ({endpoint}): {error}", file=sys.stderr)
        return
    for item in response:
        player = normalize_player(item, league_name)
        if player["id"] is not None:
            existing = player_map.get(player["id"])
            if existing:
                existing["goals"] = max(existing["goals"], player["goals"])
                existing["assists"] = max(existing["assists"], player["assists"])
                existing["appearances"] = player["appearances"] or existing["appearances"]
                existing["rating"] = player["rating"] or existing["rating"]
            else:
                player_map[player["id"]] = player


def refresh(api_key, force=False):
    now = datetime.now(ZoneInfo("Europe/Copenhagen"))
    if not force and now.hour != 6:
        print(f"Skipping scheduled run at {now:%H:%M} Copenhagen time; the daily refresh runs at 06:00.")
        return False
    if not api_key:
        print("FOOTBALL_API_KEY is not set. Keeping the current snapshot; add a free API-FOOTBALL key as a repository secret.")
        return False

    season = int(os.environ.get("FOOTBALL_SEASON", str(now.year)))
    client = ApiClient(api_key)
    raw_leagues = client.get("leagues", {"season": season})
    available = []
    for entry in raw_leagues:
        country = entry.get("country") or {}
        league = entry.get("league") or {}
        if country.get("code") not in EUROPE_CODES or league.get("type") != "League":
            continue
        current_season = choose_current_season(entry.get("seasons") or [])
        if current_season is None:
            continue
        available.append({
            "id": league.get("id"),
            "name": league.get("name", "Unknown league"),
            "logo": league.get("logo"),
            "country": country.get("name", "Europe"),
            "country_code": country.get("code"),
            "season": current_season,
            "standings": [],
            "status": "Waiting for refresh"
        })
    available.sort(key=league_priority)

    for league in available:
        if client.requests >= STANDINGS_BUDGET:
            league["status"] = "Not refreshed today (free provider request limit)"
            continue
        if client.requests:
            time.sleep(REQUEST_DELAY_SECONDS)
        try:
            league["standings"] = fetch_league_payload(client, league, league["season"])
            league["status"] = "Standings not available from provider" if not league["standings"] else "Updated"
            league["updated_at"] = now.isoformat()
        except ProviderError as error:
            league["status"] = "Standings not available from provider"
            print(f"Standings unavailable for {league['name']} ({league['country']}): {error}", file=sys.stderr)

    player_map = {}
    player_targets = [item for item in available if item["standings"]]
    player_targets.sort(key=lambda item: (0 if item["id"] in PREFERRED_LEAGUE_IDS else 1, item["name"]))
    for league in player_targets:
        if client.requests + 2 > LOCAL_API_BUDGET:
            break
        for endpoint in ("players/topscorers", "players/topassists"):
            if client.requests >= LOCAL_API_BUDGET:
                break
            time.sleep(REQUEST_DELAY_SECONDS)
            fetch_top_players(client, league["id"], league["season"], league["name"], endpoint, player_map)

    dataset = {
        "provider": "API-FOOTBALL",
        "provider_url": "https://www.api-football.com/",
        "fetched_at": now.isoformat(),
        "season": season,
        "status": "updated",
        "api_requests_used": client.requests,
        "api_daily_budget": LOCAL_API_BUDGET,
        "leagues": available,
        "players": sorted(player_map.values(), key=lambda player: (-player["goals"], -player["assists"], player["name"]))
    }
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATA_PATH.write_text(json.dumps(dataset, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved {len(available)} European leagues and {len(dataset['players'])} player records using {client.requests} provider requests.")
    return True


if __name__ == "__main__":
    force = "--force" in sys.argv or os.environ.get("FORCE_FOOTBALL_REFRESH") == "true"
    refresh(os.environ.get("FOOTBALL_API_KEY"), force=force)
