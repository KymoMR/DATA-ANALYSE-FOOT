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
UA = "Mozilla/5.0 (projet perso, 1 requete par championnat et par jour)"
OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "players.js"


def current_season():
    """Understat nomme la saison par son année de début (2026 = 2026/27)."""
    t = datetime.date.today()
    return t.year if t.month >= 8 else t.year - 1


def fetch_players(code, season):
    # Méthode 1 : l'endpoint JSON utilisé par le site
    r = requests.get(f"https://understat.com/getLeagueData/{code}/{season}",
                     headers={"User-Agent": UA, "X-Requested-With": "XMLHttpRequest",
                              "Referer": f"https://understat.com/league/{code}/{season}"}, timeout=60)
    if r.ok:
        try:
            return r.json()["players"]
        except (ValueError, KeyError):
            pass
    # Méthode 2 : ancien format, JSON caché dans la page
    page = requests.get(f"https://understat.com/league/{code}/{season}", headers={"User-Agent": UA}, timeout=60)
    page.raise_for_status()
    m = re.search(r"playersData\s*=\s*JSON\.parse\('(.*?)'\)", page.text)
    if not m:
        raise RuntimeError(f"Données introuvables pour {code} {season}")
    return json.loads(codecs.escape_decode(m.group(1).encode("utf-8"))[0].decode("utf-8"))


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
