# AniMatch

**Find the right episode for every anime.** Formerly AnimeMatch.

![AniMatch's settings window](docs/screenshots/settings-light.png#gh-light-mode-only)
![AniMatch's settings window](docs/screenshots/settings-dark.png#gh-dark-mode-only)

AniMatch is a [MediaFlo](https://github.com/mjtappert/MediaFlo) plugin that adds [AniDB](https://anidb.net) as a
metadata source. MediaFlo searches it beside TMDB, TheTVDB, and TVmaze in **Find matches** and **Match all**, and you
can make it MediaFlo's preferred source for your anime.

From AniDB, AniMatch fills in episode and movie titles in English, romaji, or Japanese, air dates, descriptions,
genres (AniDB's strongest non-spoiler tags), the animation studio, directors, the main voice cast, and AniDB's rating,
plus the AniDB poster. It also adds three fields of its own to the Metadata tab, which MediaFlo embeds in the video and
writes in the .nfo file: **AniDB ID**, **AniDB rating**, and **Anime type** (TV Series, Movie, OVA, and so on). The
.nfo file names the match with `<uniqueid type="anidb">`.

![MediaFlo's Match window with results from AniDB](docs/screenshots/match-light.png)

It needs **MediaFlo 1.14.5 or later**: AniMatch draws its window with MediaFlo's shared plugin controls, and MediaFlo
1.14.5 refuses to install it on anything older. MediaFlo before 1.14.5 does not check, so update MediaFlo first.

## Install

In MediaFlo, open **Settings → Plugins → Install a plugin** and enter `mjtappert/AniMatch`, or install the `.zip`
from the latest [release](https://github.com/mjtappert/AniMatch/releases).

## Set up

1. Open **AniMatch** from MediaFlo's main window, or click **Open settings** beside AniDB in **Settings → Matching &
   metadata**.
2. Under **Matching**, choose the **Title language** and whether to **Map TV seasons to AniDB entries**. Turn on **Use
   AniDB as MediaFlo's preferred source** to search AniDB first; it takes effect at once.
3. AniDB asks every app to use a registered client. AniMatch's registered client, `animematch` version 1, is filled
   in under **AniDB** and works for everyone, so there is nothing to register. To use an HTTP client you registered
   yourself, enter its name and version there instead.

Changes save as you make them: the title language and season mapping at once, the client name and version when you leave the field.

The **AniDB** card also shows whether AniDB is ready or paused after a ban, and **Cache** shows how many anime AniMatch
keeps on this computer. **Clear cache** forgets them, so each is fetched again when next needed; AniDB's title list,
the season mapping, and any ban pause are kept.

With MediaFlo 1.17.0 or later, MediaFlo on another of your computers can do the same through **Remote MediaFlo**: see
whether AniDB is ready and how much is cached, choose the preferred source, title language, and season mapping (saved
at once), and clear the cache. The AniDB client stays as set on this computer.

## Seasons and specials

AniDB lists each season of a show as its own anime and numbers its episodes from 1. AniMatch maps MediaFlo's
seasons onto that:

- **Season 0** is AniDB's specials: `S00E03` is AniDB's special S3.
- **Other seasons** come from the AniDB entry for that season, found with the community
  [Anime-Lists](https://github.com/Anime-Lists/anime-lists) mapping. `S02E15` of a show whose second season is split
  into two AniDB entries is episode 3 of the second one. The show's name and year stay those of the show you matched.
- Without a mapping, or with **Map TV seasons to AniDB entries** off, the episode is looked up in the anime you matched.

## How it follows AniDB's rules

- **One request every 2.5 seconds at most.** AniDB allows one every two; MediaFlo enforces the pause across every
  search and fetch AniMatch makes.
- **Everything is cached** in MediaFlo's plugin data folder. An anime is never fetched again within 24 hours, or 7 days
  once it has finished airing.
- **Search works on this computer.** AniDB has no search API, so AniMatch downloads AniDB's title list at most once
  a day, only when you search, and keeps the old copy if a new one cannot be had. If the very first download fails,
  it tries again after an hour. New titles can take a day to appear,
  and search results have no year until the anime has been fetched once.
- **Bans are respected.** If AniDB ever reports a ban, AniMatch stops asking AniDB for 24 hours and says so.
- **A registered client** names every request: AniMatch's own, `animematch` version 1, unless you enter yours.

The Anime-Lists mapping comes from GitHub, not AniDB, and is downloaded at most once a week.

## Credits

Anime information from AniDB ([anidb.net](https://anidb.net)), used under AniDB's API terms. AniMatch is not
affiliated with or endorsed by AniDB. The **ⓘ** button in AniMatch's window shows this credit. The AniDB name and
logo belong to AniDB.

Season mapping from the community [Anime-Lists](https://github.com/Anime-Lists/anime-lists) project.

## Develop

```sh
python -m unittest discover -s tests
```

The tests use fixture replies and never contact AniDB. To try a local copy, point **Settings → Plugins → Plugin
folder** at this folder.

### Adding another source

AniMatch keeps each provider in its own module so others, such as AniList, MyAnimeList, or Kitsu, can follow:

- `providers/__init__.py` holds the registry and the `Provider` base class: `KEY`, name, site, attribution, logos,
  `FIELDS`, `UNIQUE_ID`, `title_url()`, `client()`, `search()`, `details()` (which raises `LookupError` for a missing
  episode), and `posters()`, which the artwork methods MediaFlo calls are built on. MediaFlo shares the plugin's data
  folder and memory among its sources, so each provider keeps its caches under its key: `folder`
  (`<data folder>/<key>`) and `memory`.
- `providers/anidb.py` is the AniDB provider: its requests, title dump, cache, and rate limit.
- `shared/` holds what any provider can use: `titles.py` (normalizing and searching titles, picking the title
  language), `cache.py` (cache ages and pause markers), and `seasons.py` (the Anime-Lists mapping, keyed by AniDB ID).
- `animematch.py` is the thin MediaFlo adapter. It offers every registered provider as one of the plugin's
  `SOURCES`, which MediaFlo knows as `animematch.<key>` (AniDB is `animematch.anidb`).

Add a module in `providers/` with a `@register`ed `Provider` subclass, import it at the end of
`providers/__init__.py`, follow that provider's terms, and give it a `ProviderCredit` in the About popup and a card of
its own in `AniMatch.qml`. MediaFlo then offers it as another source, and the Matching card shows a
**Use … as MediaFlo's preferred source** switch for it on its own (one source can be preferred at a time).

## License

MIT
