"""TV seasons for anime, from the community Anime-Lists mapping (https://github.com/Anime-Lists/anime-lists).

Anime-Lists maps each AniDB anime to a TheTVDB show and season with an episode offset. It is keyed by AniDB ID, but a
provider with other IDs can use it once it knows an anime's AniDB ID. The list is downloaded at most once a week; when
a new copy cannot be had, the old one is used.
"""

import threading
import xml.etree.ElementTree as ElementTree

import requests

from . import cache

MAPPING_URL = "https://raw.githubusercontent.com/Anime-Lists/anime-lists/master/anime-list-master.xml"
FILE_NAME = "anime-list-master.xml"
# The mapping is shared by every provider, so it has its own folder in the plugin's data folder and its own memory key.
FOLDER = "anime-lists"
MEMORY_KEY = "shared:anime-lists"
_LOCK = threading.Lock()


def parse(content):
    """{aid: (tvdbid, defaulttvdbseason, episodeoffset)} and {tvdbid: [aid, ...]} from the mapping."""
    by_aid, by_show = {}, {}
    for anime in ElementTree.fromstring(content).iter("anime"):
        try:
            aid = int(anime.get("anidbid"))
        except (TypeError, ValueError):
            continue
        show = anime.get("tvdbid") or ""
        if not show.isdigit():
            continue
        try:
            offset = int(anime.get("episodeoffset") or 0)
        except ValueError:
            offset = 0
        by_aid[aid] = (show, anime.get("defaulttvdbseason") or "", offset)
        by_show.setdefault(show, []).append(aid)
    return by_aid, by_show


class AnimeLists:
    def __init__(self, host):
        self.host = host

    def mapping(self):
        with _LOCK:
            folder = self.host.data_folder / FOLDER
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / FILE_NAME
            if not cache.fresh(path, cache.WEEK):
                try:
                    response = self.host.session.get(MAPPING_URL, timeout=60)
                    response.raise_for_status()
                    parse(response.content)
                    path.write_bytes(response.content)
                except (requests.RequestException, ElementTree.ParseError):
                    if not path.is_file():
                        return {}, {}
                    path.touch()
            stamp = path.stat().st_mtime
            found = self.host.memory.get(MEMORY_KEY)
            if found is None or found[0] != stamp:
                found = self.host.memory[MEMORY_KEY] = (stamp, *parse(path.read_bytes()))
            return found[1], found[2]

    def place(self, aid, season, episode):
        """(aid, episode) for `season`, `episode` of the show AniDB lists as `aid`: of the AniDB anime that share its
        TheTVDB show and default to `season`, the one with the largest episode offset below `episode`, with the episode
        counted from that anime's first. `aid` and `episode` unchanged when the mapping does not say."""
        if season < 1:
            return aid, episode
        by_aid, by_show = self.mapping()
        if aid not in by_aid:
            return aid, episode
        show = by_aid[aid][0]
        candidates = [(by_aid[other][2], other) for other in by_show.get(show, [])
                      if by_aid[other][1] == str(season) and by_aid[other][2] < episode]
        if not candidates:
            return aid, episode
        offset, chosen = max(candidates)
        return chosen, episode - offset
