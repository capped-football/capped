# Weekly update

How the scores on capped.football get refreshed. Written so a person or an agent can follow it.

## Inputs

- `players.json`: the pool. FotMob id, country, position group (C centre back, B fullback, M midfielder, A attacker), club, league code.
- `clubs.json`: Opta Power Rankings rating (0 to 100) for each club in the pool.
- `fotmob.json`: one summary row per player, produced by `pull_fotmob.js` and `ingest.py`.
- `teams.json`: FotMob team name to the club name and league code used on the site.

## Steps

1. **FotMob.** Open any player page on www.fotmob.com in a normal browser and run `pull_fotmob.js` in the page.
   - Senior pool: `cappedReset()` then `cappedStart(PLAYERS)`, where PLAYERS is `players.json` as `{id, nat, name}`. It returns at once.
     Call `cappedProgress()` every half minute until `done` is true and `errs` is empty (about 1.5 seconds a player; slower if the tab is hidden).
     If interrupted, run `cappedStart` again with only the players that have no row yet. Do not reset.
   - U20 pool: `await cappedYouthSquads()` reads the youth national team squads, then `cappedYouthStart()` and poll `cappedYouthProgress()`.
   - `cappedSave()` downloads everything as `capped_pull.txt`. The owner has to allow the download and give read access to the Downloads folder.
   - Then `python3 pipeline/ingest.py capped_pull.txt` and `python3 pipeline/ingest_youth.py capped_pull.txt`. Read the notes they print.
2. **Opta.** Open https://dataviz.theanalyst.com/opta-power-rankings/ and run `pull_opta.js` in the page. `await cappedOptaScrape()`
   reads the top 2,000 clubs. `cappedOpta(CLUBS)`, with CLUBS the `clubs` object from `clubs.json`, returns one `Club|rating|rank` line per club (rank is the club's place in the world table, shown on player pages).
   Save that as `opta.txt` and run `python3 pipeline/opta_update.py opta.txt <date>`. Clubs marked `estimate` are outside the table and keep the default.
2b. **Market values (monthly is enough).** Open any page on www.transfermarkt.com, run `pull_tm.js` in the page, `tmStart(LIST)` with LIST as `[name, birth year, club]` from `players.json`, poll `tmProgress()`, then save `tmOut()` as `tm.txt` and run `python3 pipeline/tm_update.py tm.txt <date>`. Values are shown on player pages and never scored. Matches under confidence 3 are not shown: check those by hand.
3. **Pool changes.** If a player has moved club, update `club` and `league` in `players.json` and add the club to `clubs.json`.
4. **League games.** In `capped_index.py`, update the games-played count for each league in `LG`.
5. **Check.** `python3 pipeline/capped_index.py --check` prints the top tens and the biggest moves without saving.
6. **Publish.** `python3 pipeline/capped_index.py` writes `data.json` and a snapshot in `history/`. Then `python3 pipeline/build_u20.py` rebuilds `u20/`, and `python3 pipeline/build_pages.py` rebuilds every page under `players/`, plus `sitemap.xml`. Run them in that order. Commit and push to `main`. The site updates in about a minute.
   Movement on the site is measured against the latest snapshot from an earlier date, so run it once per update, not repeatedly on different dates.

## Stop and ask a person when

- FotMob or Opta shows a verification check, or returns errors. Do not work around it.
- A player moves more than 8 points in a week, or a row comes back with far fewer minutes than last week.
- The league shown in a player's `lg` field is not the league in `players.json` (usually a transfer).
- Fewer rows come back than there are players.

In those cases leave the affected players on last week's numbers and say so in the summary.

## Known limits

- FotMob match logs cover about the last 12 months.
- "This season" means club matches after 20 July 2026. Change `SEASON_START` in `pull_fotmob.js` each summer.
- League minutes for a player who changed clubs mid-season can include the old club's league.
- Olympiacos' Opta rating is an estimate.
- Clubs outside Opta's top 2,000 use the default rating in `clubs.json`.
- A player who changed clubs keeps ratings earned at the old club, valued at the new club's level, until enough new matches replace them.
