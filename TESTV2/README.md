# Foot Lab · Top 5 européen

Site statique (HTML/JS) qui compare des joueurs des 5 grands championnats.
Les données viennent d'Understat et sont mises à jour chaque jour par GitHub Actions.

- `index.html` : le site
- `data/players.js` : les stats (écrasé à chaque mise à jour)
- `scripts/update.py` : récupère les stats de la saison en cours
- `.github/workflows/update.yml` : lance le script tous les jours
