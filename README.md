# j-stumpers-data

Feed for the **J! Stumpers** app on the Glance Dev Network: a Final Jeopardy!
clue that stumped all three players, picked at random each day from every
three-player Final where nobody got it right.

- `feed` branch: `today.json` (today's stumper: category, clue, correct
  response, each player's response and wager, air date), rebuilt daily.
- `model/build_feed.py`: runs once a day (3:02 AM Eastern). It checks the
  current season for new games, picks today's stumper (no repeats until the
  whole pool has been shown), then pulls one older season working back to
  Season 1, saving progress as it goes.
- `model/state/stumpers.json`: the pool. `model/state/state.json`: progress.

Responses are corrected when the host's comment spells a name differently
(the archive is typed by volunteers).

Data: [J! Archive](https://j-archive.com), fetched at its 20-second crawl
delay. Not affiliated with Jeopardy! or Jeopardy Productions, Inc.
