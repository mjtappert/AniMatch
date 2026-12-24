"""AniDB (https://anidb.net) as an AniMatch provider.

AniDB's rules for its HTTP API, which this provider follows (https://wiki.anidb.net/HTTP_API_Definition):
- Every request names a client registered at anidb.net and its version: AniMatch's registered "animatch" version
  1, unless the plugin window names another.
- Never more than one request every two seconds: host.wait(2.5) comes before every request to AniDB, the title dump
  included, and MediaFlo shares that pause across every thread and client of this plugin.
- Cache everything: each anime is kept on disk and never asked for again within 24 hours (7 days once it has finished
  airing), and the daily title dump is downloaded at most once a day.
- A ban ("Banned" in a reply) stops every AniDB request from this plugin for 24 hours.
- Searching has no API: titles come from AniDB's daily dump (anime-titles.xml.gz), searched on this computer.

Seasons: AniDB gives each season its own anime ID and numbers its episodes from 1. Season 0 is AniDB's specials (S1,
S2, ...). Other seasons are mapped to the AniDB entry that holds them with the community Anime-Lists mapping.
"""

import gzip
import re
import threading
import xml.etree.ElementTree as ElementTree
from datetime import date

import requests

from animematch_shared import cache
from animematch_shared.seasons import AnimeLists
from animematch_shared.titles import TitleIndex, pick_title

from . import Provider, register

API = "http://api.anidb.net:9001/httpapi"
TITLES_URL = "https://anidb.net/api/anime-titles.xml.gz"
IMAGE_URL = "https://cdn.anidb.net/images/main/{}"
DEFAULT_CLIENT = "animatch"
# The client's name before AniMatch was renamed; AniDB no longer knows it, so a saved copy means the default.
RENAMED_CLIENT = "animematch"
DEFAULT_CLIENT_VERSION = "1"

# AniDB allows one request every two seconds; a little more leaves room for clock jitter.
REQUEST_GAP = 2.5
BAN_PAUSE = cache.DAY
RESULTS = 10
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
CAST_TYPES = ("main character in", "secondary cast in")
_LOCK = threading.RLock()


def plain_description(text):
    """AniDB's description without its link markup: "http://anidb.net/ch123 [Name]" becomes "Name"."""
    text = re.sub(r"https?://\S+\s*\[([^\]]*)\]", r"\1", text or "")
    return re.sub(r"[ \t]+", " ", text).strip()


def year_of(text):
    return text[:4] if text and re.match(r"\d{4}", text) else ""


def score_text(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return ""
    return f"{number:.2f}" if 0 < number <= 10 else ""


def joined(names, limit=None):
    found = list(dict.fromkeys(name.strip() for name in names if name and name.strip()))
    return "; ".join(found[:limit])


def unzip(content):
    return gzip.decompress(content) if content[:2] == b"\x1f\x8b" else content


def parse_titles(content):
    """The title dump as {aid: [(type, language, title), ...]}."""
    titles = {}
    for anime in ElementTree.fromstring(unzip(content)).iter("anime"):
        try:
            aid = int(anime.get("aid"))
        except (TypeError, ValueError):
            continue
        titles[aid] = [(title.get("type") or "syn", title.get(XML_LANG) or "", title.text or "")
                       for title in anime.iter("title") if (title.text or "").strip()]
    return titles


class Anime:
    """The parts of an AniDB anime reply AniMatch uses."""

    def __init__(self, aid, content):
        node = ElementTree.fromstring(content)
        self.aid = aid
        self.node = node
        self.kind = (node.findtext("type") or "").strip()
        self.start = (node.findtext("startdate") or "").strip()
        self.end = (node.findtext("enddate") or "").strip()
        self.titles = [(title.get("type") or "syn", title.get(XML_LANG) or "", title.text or "")
                       for title in node.findall("titles/title") if (title.text or "").strip()]
        self.description = plain_description(node.findtext("description"))
        self.picture = (node.findtext("picture") or "").strip()
        self.rating = score_text(node.findtext("ratings/permanent"))

    @property
    def finished(self):
        return bool(self.end) and self.end <= date.today().isoformat()

    @property
    def image(self):
        return IMAGE_URL.format(self.picture) if self.picture else None

    def creators(self, kind):
        return joined(name.text for name in self.node.findall("creators/name") if name.get("type") == kind)

    def genres(self):
        """Up to five of the anime's strongest tags (weight 400 or more), leaving out spoilers."""
        tags = []
        for tag in self.node.findall("tags/tag"):
            if tag.get("localspoiler") == "true" or tag.get("globalspoiler") == "true":
                continue
            try:
                weight = int(tag.get("weight") or 0)
            except ValueError:
                continue
            name = (tag.findtext("name") or "").strip()
            if weight >= 400 and name:
                tags.append((-weight, name[:1].upper() + name[1:]))
        return ", ".join(dict.fromkeys(name for _, name in sorted(tags, key=lambda tag: tag[0])[:5]))

    def cast(self):
        characters = self.node.findall("characters/character")
        return joined((seiyuu.text for kind in CAST_TYPES for character in characters if character.get("type") == kind
                       for seiyuu in character.findall("seiyuu")), 10)

    def episode(self, number, special=False):
        """The regular <episode> numbered `number`, or with `special`, AniDB's special S`number`."""
        for episode in self.node.findall("episodes/episode"):
            epno = episode.find("epno")
            text = (epno.text or "").strip().upper() if epno is not None else ""
            if special and text.startswith("S"):
                text = text[1:]
            elif special or not text.isdigit():
                continue
            if text.isdigit() and int(text) == number:
                return episode
        return None

    def values(self):
        return {"description": self.description, "genre": self.genres(), "studio": self.creators("Animation Work"),
                "directors": self.creators("Direction"), "cast": self.cast(), "viewer_score": self.rating,
                "anidb_id": str(self.aid), "anidb_rating": self.rating, "anime_type": self.kind}


def episode_title(episode, language):
    titles = {title.get(XML_LANG): (title.text or "").strip() for title in episode.findall("title")}
    first = {"english": "en", "romaji": "x-jat", "japanese": "ja"}.get(language, "en")
    return next((titles[lang] for lang in (first, "en", "x-jat", "ja") if titles.get(lang)), "")


def clean(values):
    return {key: value for key, value in values.items() if value not in (None, "")}


@register
class AniDB(Provider):
    KEY = "anidb"
    NAME = "AniDB"
    KINDS = ("tv", "movie")
    SITE = "https://anidb.net"
    ATTRIBUTION = ("Anime information from AniDB (anidb.net), used under AniDB's API terms. "
                   "AniMatch is not affiliated with or endorsed by AniDB.")
    # A plain text badge drawn for AniMatch, not AniDB's own logo.
    LOGO = "anidb.svg"
    LOGO_DARK = "anidb-dark.svg"
    UNIQUE_ID = "anidb"
    FIELDS = {
        "anidb_id": {"label": "AniDB ID", "mkv": "ANIDB_ID", "mp4": "ANIDB_ID", "nfo": "anidbid"},
        "anidb_rating": {"label": "AniDB rating"},
        "anime_type": {"label": "Anime type"},
    }

    def __init__(self, host):
        super().__init__(host)
        client = re.sub(r"[^a-z0-9]", "", str(self.option("client", "")).strip().lower())
        version = re.sub(r"\D", "", str(self.option("clientVersion", "")).strip())
        self.client_name = DEFAULT_CLIENT if client in ("", RENAMED_CLIENT) else client
        self.client_version = version or DEFAULT_CLIENT_VERSION
        self.seasons = AnimeLists(host)

    @staticmethod
    def title_url(kind, identifier):
        return f"https://anidb.net/anime/{identifier}"

    # Requests to AniDB ------------------------------------------------------------------------------------------

    def check_ban(self):
        left = cache.paused_for(self.folder / "banned", BAN_PAUSE)
        if left:
            hours = max(1, round(left / cache.HOUR))
            raise ValueError(f"AniDB has banned requests from this computer for now. AniMatch will not ask AniDB again "
                             f"for about {hours} hour{'s' if hours != 1 else ''}, as AniDB's rules require.")

    def banned(self):
        cache.mark(self.folder / "banned")
        raise ValueError("AniDB has banned requests from this computer. AniMatch will not ask AniDB again for 24 "
                         "hours, as AniDB's rules require.")

    def get(self, url, **params):
        """One request to AniDB, after the ban check and the shared two-and-a-half-second pause."""
        self.check_ban()
        self.host.wait(REQUEST_GAP)
        response = self.host.session.get(url, params=params or None, timeout=30)
        content = unzip(response.content or b"")
        # AniDB's errors are short replies such as <error>Banned</error>, sometimes with an HTTP error status.
        if len(content) < 300 and b"banned" in content.lower():
            self.banned()
        response.raise_for_status()
        return content

    def anime_content(self, aid):
        content = self.get(API, request="anime", client=self.client_name, clientver=self.client_version, protover=1, aid=aid)
        try:
            node = ElementTree.fromstring(content)
        except ElementTree.ParseError as error:
            raise ValueError("AniDB sent a reply AniMatch could not read.") from error
        if node.tag == "error":
            text = (node.text or "").strip()
            if "banned" in text.lower():
                self.banned()
            if node.get("code") == "302" or "client" in text.lower():
                raise ValueError(f'AniDB refused the request: the client "{self.client_name}" version {self.client_version} '
                                 "is not registered with AniDB. Check the client name and version under AniDB in "
                                 "AniMatch's settings.")
            raise ValueError(f"AniDB: {text or 'the request failed'}.")
        return content

    def anime(self, aid):
        """The anime `aid`, from memory, the disk cache, or AniDB. A cached anime is not asked for again within 24 hours,
        or 7 days once it has finished airing."""
        aid = int(aid)
        with _LOCK:
            path = self.folder / "anime" / f"{aid}.xml"
            cached = self.cached_anime(aid)
            if cached is not None and cache.fresh(path, cache.WEEK if cached.finished else cache.DAY):
                return cached
            try:
                content = self.anime_content(aid)
            except (requests.RequestException, ValueError):
                # An older copy beats none, also while AniDB has paused this computer.
                if cached is not None:
                    return cached
                raise
            found = Anime(aid, content)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            self.memory.setdefault("anime", {})[aid] = found
            return found

    def cached_anime(self, aid):
        """The anime `aid` when it is in memory or on disk, without asking AniDB."""
        known = self.memory.setdefault("anime", {})
        path = self.folder / "anime" / f"{aid}.xml"
        if aid not in known and path.is_file():
            try:
                known[aid] = Anime(aid, path.read_bytes())
            except (OSError, ElementTree.ParseError):
                return None
        return known.get(aid)

    # The title dump and search ----------------------------------------------------------------------------------

    def titles(self):
        """A TitleIndex of AniDB's daily title dump, downloaded at most once a day and only when a search needs it.
        When a new copy cannot be had, the old one is used. Without any copy, a failed download is tried again after
        an hour rather than a day."""
        with _LOCK:
            path = self.folder / "anime-titles.xml.gz"
            attempt = self.folder / "anime-titles.attempt"
            if not cache.fresh(path, cache.DAY) and not self.tried_titles(attempt, path.is_file()):
                try:
                    content = self.get(TITLES_URL)
                    self.mark_titles_attempt(attempt)
                    if not parse_titles(content):
                        raise ValueError("AniDB's title list came back empty. Try again later.")
                    path.write_bytes(gzip.compress(content))
                except requests.HTTPError:
                    # AniDB answered, so this counts as an attempt even though it failed.
                    self.mark_titles_attempt(attempt)
                except (requests.RequestException, ElementTree.ParseError, OSError, ValueError) as error:
                    if not path.is_file() and isinstance(error, ValueError):
                        raise
            if not path.is_file():
                raise ValueError("Could not download AniDB's title list, which searching needs. AniMatch tries "
                                 "again within the hour.")
            stamp = path.stat().st_mtime
            index = self.memory.get("titles")
            if index is None or index[0] != stamp:
                index = self.memory["titles"] = (stamp, TitleIndex(parse_titles(path.read_bytes())))
            return index[1]

    @staticmethod
    def tried_titles(attempt, have_copy):
        """Whether the title dump was asked for recently enough to wait: a day with a copy on disk, an hour without.
        An attempt at another address, such as one an older AniMatch used, does not count."""
        try:
            address = attempt.read_text(encoding="utf-8").strip()
        except OSError:
            return False
        return address == TITLES_URL and cache.fresh(attempt, cache.DAY if have_copy else cache.HOUR)

    @staticmethod
    def mark_titles_attempt(attempt):
        attempt.parent.mkdir(parents=True, exist_ok=True)
        attempt.write_text(TITLES_URL, encoding="utf-8")

    def search(self, kind, query):
        index = self.titles()
        return [self.result(kind, aid, index.titles[aid]) for aid in index.search(query, RESULTS)]

    def result(self, kind, aid, titles):
        found = {"id": aid, "name" if kind == "tv" else "title": pick_title(titles, self.language),
                 "original_name": pick_title(titles, "romaji")}
        # Only what is already cached: search never asks AniDB for an anime.
        anime = self.cached_anime(aid)
        if anime is not None:
            found["first_air_date" if kind == "tv" else "release_date"] = anime.start
            found["overview"] = anime.description
            if anime.image:
                found["poster_path"] = anime.image
        return found

    def series_title(self, aid):
        try:
            titles = self.titles().titles
        except ValueError:
            titles = {}
        return pick_title(titles.get(aid) or self.anime(aid).titles, self.language)

    # Details and artwork ----------------------------------------------------------------------------------------

    def place(self, aid, season, episode):
        return self.seasons.place(aid, season, episode) if self.map_seasons else (aid, episode)

    def details(self, item, result):
        aid = int(result["id"])
        if item.kind == "movie":
            anime = self.anime(aid)
            values = {"title": pick_title(anime.titles, self.language), "date": anime.start, **anime.values()}
            return clean(values), anime.image
        special = item.season == 0
        source, number = self.place(aid, item.season, item.episode)
        anime = self.anime(source)
        episode = anime.episode(number, special)
        if episode is None:
            label = f"special S{number}" if special else f"episode {number}"
            raise LookupError(f"AniDB has no {label} for {pick_title(anime.titles, self.language)}.")
        series = anime if source == aid else self.anime(aid)
        values = anime.values()
        summary = plain_description(episode.findtext("summary"))
        if summary:
            values["description"] = summary
        values.update(title=episode_title(episode, self.language), date=(episode.findtext("airdate") or "").strip(),
                      series=self.series_title(aid), series_year=year_of(series.start), season=str(item.season),
                      episode=str(item.episode), episode_id=f"S{item.season:02d}E{item.episode:02d}")
        return clean(values), anime.image or series.image

    def aired_episode(self, identifier, item):
        # AniDB's per-season numbering does not line up with TVmaze's reliably, so MediaFlo is not given a guess.
        return None

    def poster(self, aid, label="AniDB poster"):
        anime = self.anime(aid)
        return [{"file_path": anime.image, "label": label}] if anime.image else []

    def posters(self, identifier, season=None):
        options = self.poster(identifier)
        if season:
            source, _ = self.place(int(identifier), season, 1)
            if source != int(identifier):
                options = self.poster(source, f"Season {season} poster") + options
        return options
