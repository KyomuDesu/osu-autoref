# <img src="./assets/AutoRef.svg" width="64" align="absmiddle" alt=""> AutoRef · beta v2.1.3

[中文](./README.md) | **English**

### DISCLAIMER: THIS IS BASICALLY VIBE CODED AND UNEXPECTED BUGS MIGHT OCCUR.

AutoRef is a Windows app for refereeing osu! tournaments. You can run qualifiers and head-to-head or team matches using your own IRC account.

[Download for Windows x64](https://github.com/KyomuDesu/osu-autoref/releases/download/beta-v2.1.3/AutoRef-Beta-v2.1.3.exe) · [Release notes](https://github.com/KyomuDesu/osu-autoref/releases/tag/beta-v2.1.3) · [Kyomu's Desktop article](https://kyomu.me/articles/9/)

AutoRef is still in beta, so please have a referee on hand during matches.

Open **Settings** in the top right to change the text size, accent colour and theme.

## Running your first match

Double-click the EXE to launch AutoRef.

1. **Sign in.** You’ll find your IRC username and password at the bottom of your [osu! account settings](https://osu.ppy.sh/home/account/edit).
2. **Create a tournament.** The setup wizard will ask for the tournament name, team size and rules.
3. **Add the mappool.** In **Pools**, select a stage and paste the beatmap IDs into the corresponding mod columns, one ID per line.
4. **Schedule a match.** Under **Matches**, click **New match**, choose the stage and enter the start time, time zone and rosters. Once you’ve checked the details, create the lobby and invite the players.

If you’re refereeing several matches at once, click **+** in the lobby tab bar to open another one. AutoRef can manage up to four qualifier lobbies or five tournament matches at a time.

osu! limits how many lobbies a non-bot account can create, so once you have four open, you’ll need to join an existing lobby for the fifth. I’d like to think nobody’s scheduling five matches at the same time with just one ref for the whole tournament.

## During a match

**What if someone doesn’t show up for qualifiers?** If players are still missing when the ready timer runs out, AutoRef waits for your call. Click **Start short-handed** to let a late player sit out a few maps or stop waiting for someone who won’t be playing at all.

**How do we call a map?** On your turn, send `NM4` or put the action before or after the code, as in `pick nm4`, `nm4 ban` or `prot nm4`. Use `p` for Pick or public Protect and `b` for Ban. Send the call on its own. A typo like `pck nm4` still works, but “how about NM4” counts as chat. If the action conflicts with the current turn, AutoRef asks you to resend the call.

**What if only one team is ready when time runs out?** Under **Timers → Ready timeout**, select **Use team timeout**. AutoRef checks players against the roster, so a blue player standing on red uses a blue timeout. If neither side is ready or the roster is unclear, the referee can click **Team timeout** in the lobby banner to check the remaining allowances. If players ready up late, AutoRef checks the lineup and starts the game automatically.

**Joining a match in progress?** Choose **Take over** and open **Review progress**. If the order is missing, select who picks and bans first. During a map, you can enter the order and click **Reload progress** after the map ends.

**When should I take over?** Click **Take over** if you need to change the map, start a game manually or settle a dispute. AutoRef pauses its own actions but keeps track of what happens in the lobby. Once the desk matches the actual state of play, click **Resume auto-ref**. If a point went to the wrong team, open **Review progress** first and correct the winner of that map. The score will update automatically.

| Lobby command | What it does |
| --- | --- |
| `!timeout` | Request a timeout. |
| `!unpause` | The player who called the timeout or a lobby referee can end it early. |
| `!ref` | Call a referee. |
| `!tb` | If TB Show is enabled, one player from each team must send this command within 60 seconds of the match ending to start it. |

## Sharing a tournament with other referees

If you’re handing off a single match, export it as JSON and send the file to the next referee. They can import it into the same stage. For a whole tournament, you can share the schedule, rosters, mappools and rules through GitHub.

**Tournament organizers** can create a private GitHub repo for the tournament and invite the other referees. In **Matches**, click **Connect GitHub**, enter `owner/repo` and save. Select all sections for the first upload.

**Other referees** can click **Import from GitHub** at the bottom of the tournament library and enter the same repo. Whenever the pool or schedule changes, click **Update** in **Matches** to get the latest version.

Everyone using sync needs to install GitHub CLI on their own computer and sign in once with `gh auth login`.

## Feedback and contributions

If something goes wrong, please [open an issue](https://github.com/KyomuDesu/osu-autoref/issues) and let me know which version you’re using, what you were doing and what happened.

I can’t cover every tournament ruleset. If yours has a few quirks and you need something really specific, feel free to fork this repo and adapt it to your tournament.

[Pull requests](https://github.com/KyomuDesu/osu-autoref/pulls) are welcome too.

## Development

Windows x64 and Python 3.12. I recommend using a virtual environment.

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -q
python -m PyInstaller --noconfirm AutoRef.spec
.\dist\AutoRef-Beta-v2.1.3.exe --self-test
```

See [autoref/match](autoref/match) for match rules, [autoref/desk](autoref/desk) for the referee desk and [web](web) for the UI. From the project root, run `python studio.py` to start AutoRef or `python -m tools.qa_views` to preview the screens offline.
