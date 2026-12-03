"""Met à jour data/players.js avec les stats Understat des 5 grands championnats.

Lancé tous les jours par GitHub Actions (voir .github/workflows/update.yml),
ou à la main :  python scripts/update.py
"""
import codecs
import datetime
import json
import pathlib
import re
import sys
import time

import requests

LEAGUES = {"EPL": "Premier League", "La_liga": "La Liga", "Bundesliga": "Bundesliga",
           "Serie_A": "Serie A", "Ligue_1": "Ligue 1"}
BROWSER = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                         "Chrome/124.0 Safari/537.36",
           "Accept-Language": "en-US,en;q=0.9"}
OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "players.js"


def current_season():
    """Understat nomme la saison par son année de début (2026 = 2026/27)."""
    t = datetime.date.today()
    return t.year if t.month >= 8 else t.year - 1


def looks_like_players(data):
    return isinstance(data, list) and data and isinstance(data[0], dict) and "player_name" in data[0]


def players_from_json(obj):
    """Cherche la liste des joueurs dans une réponse JSON, quelle que soit son enveloppe."""
    if looks_like_players(obj):
        return obj
    if isinstance(obj, dict):
        for key in ("players", "response", "data"):
            if key in obj:
                found = players_from_json(obj[key])
                if found:
                    return found
    return None


def players_from_page(html):
    """Cherche, dans la page, un bloc JSON.parse('...') qui contient les joueurs."""
    for m in re.finditer(r"JSON\.parse\(\s*(['\"])(.*?)\1\s*\)", html, re.S):
        try:
            data = json.loads(codecs.escape_decode(m.group(2).encode("utf-8"))[0].decode("utf-8"))
        except Exception:
            continue
        found = players_from_json(data)
        if found:
            return found
    return None


def short(text, n=160):
    return re.sub(r"\s+", " ", text)[:n]


def fetch_players(code, season):
    """Essaie 3 méthodes, et si tout échoue explique précisément ce qu'on a reçu."""
    s = requests.Session()
    s.headers.update(BROWSER)
    page_url = f"https://understat.com/league/{code}/{season}"
    ajax = {"X-Requested-With": "XMLHttpRequest", "Referer": page_url,
            "Accept": "application/json, text/javascript, */*; q=0.01"}
    notes = []

    # 1) la page du championnat (données JSON cachées dans la page)
    page = s.get(page_url, timeout=60)
    found = players_from_page(page.text) if page.ok else None
    if found:
        return found
    names = re.findall(r"var\s+(\w+)\s*=", page.text)[:12]
    notes.append(f"page HTTP {page.status_code}, {len(page.text)} car., variables JS: {names}, début: «{short(page.text)}»")

    # 2) l'endpoint JSON utilisé par le site
    api = s.get(f"https://understat.com/getLeagueData/{code}/{season}", headers=ajax, timeout=60)
    try:
        found = players_from_json(api.json()) if api.ok else None
    except ValueError:
        found = None
    if found:
        return found
    notes.append(f"getLeagueData HTTP {api.status_code}, début: «{short(api.text)}»")

    # 3) l'endpoint POST des stats joueurs
    post = s.post("https://understat.com/main/getPlayersStats/", data={"league": code, "season": season},
                  headers=ajax, timeout=60)
    try:
        found = players_from_json(post.json()) if post.ok else None
    except ValueError:
        found = None
    if found:
        return found
    notes.append(f"getPlayersStats HTTP {post.status_code}, début: «{short(post.text)}»")

    raise RuntimeError(f"Données introuvables pour {code} {season}.\n  " + "\n  ".join(notes))


def clean(p, league):
    f = lambda k: float(p.get(k) or 0)
    return {"id": int(p["id"]), "n": p["player_name"], "t": p["team_title"], "l": league, "pos": p.get("position", ""),
            "g": int(f("games")), "min": int(f("time")), "goals": int(f("goals")), "a": int(f("assists")),
            "npg": int(f("npg")), "sh": int(f("shots")), "kp": int(f("key_passes")),
            "xg": round(f("xG"), 2), "npxg": round(f("npxG"), 2), "xa": round(f("xA"), 2),
            "xgc": round(f("xGChain"), 2), "xgb": round(f("xGBuildup"), 2),
            "yc": int(f("yellow_cards")), "rc": int(f("red_cards"))}


def main():
    season = current_season()
    players = []
    for code, name in LEAGUES.items():
        rows = fetch_players(code, season)
        kept = [clean(p, name) for p in rows if float(p.get("time") or 0) > 0]
        print(f"{name}: {len(kept)} joueurs")
        players += kept
        time.sleep(3)  # on reste poli avec le site
    if len(players) < 500:
        sys.exit("Trop peu de joueurs récupérés : on garde l'ancien fichier.")
    data = {"season": season, "updated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "demo": False, "players": players}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("window.FOOT_DATA = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    print(f"OK : {len(players)} joueurs écrits dans {OUT}")


if __name__ == "__main__":
    main()
