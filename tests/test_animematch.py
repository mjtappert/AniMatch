import gzip
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests  # noqa: E402

import animematch  # noqa: E402

anidb = sys.modules["animematch_providers.anidb"]
seasons = sys.modules["animematch_shared.seasons"]
cache = sys.modules["animematch_shared.cache"]

TITLES = """<?xml version="1.0" encoding="UTF-8"?>
<animetitles>
  <anime aid="100">
    <title type="main" xml:lang="x-jat">Shingeki no Kyojin</title>
    <title type="official" xml:lang="en">Attack on Titan</title>
    <title type="official" xml:lang="ja">進撃の巨人</title>
    <title type="short" xml:lang="en">AoT</title>
  </anime>
  <anime aid="200">
    <title type="main" xml:lang="x-jat">Shingeki no Kyojin (2017)</title>
    <title type="official" xml:lang="en">Attack on Titan Season 2</title>
  </anime>
  <anime aid="300">
    <title type="main" xml:lang="x-jat">Kimi no Na wa.</title>
    <title type="official" xml:lang="en">Your Name.</title>
    <title type="syn" xml:lang="en">Attack Titan Fan Movie</title>
  </anime>
</animetitles>
"""

ANIME_100 = """<?xml version="1.0" encoding="UTF-8"?>
<anime id="100" restricted="false">
  <type>TV Series</type>
  <episodecount>25</episodecount>
  <startdate>2013-04-07</startdate>
  <enddate>2013-09-29</enddate>
  <titles>
    <title xml:lang="x-jat" type="main">Shingeki no Kyojin</title>
    <title xml:lang="en" type="official">Attack on Titan</title>
    <title xml:lang="ja" type="official">進撃の巨人</title>
  </titles>
  <creators>
    <name id="1" type="Direction">Araki Tetsurou</name>
    <name id="2" type="Animation Work">Wit Studio</name>
    <name id="3" type="Music">Sawano Hiroyuki</name>
  </creators>
  <description>Humanity lives behind walls. Based on the manga by http://anidb.net/cr123 [Isayama Hajime].</description>
  <ratings><permanent count="100">8.123</permanent><temporary count="10">8.3</temporary></ratings>
  <picture>100.jpg</picture>
  <tags>
    <tag id="1" weight="600" localspoiler="false" globalspoiler="false"><name>action</name></tag>
    <tag id="2" weight="500" localspoiler="false" globalspoiler="false"><name>dark fantasy</name></tag>
    <tag id="3" weight="600" localspoiler="true" globalspoiler="false"><name>secret identity</name></tag>
    <tag id="4" weight="200" localspoiler="false" globalspoiler="false"><name>military</name></tag>
  </tags>
  <characters>
    <character id="1" type="appears in"><name>Extra</name><seiyuu id="9">Extra Voice</seiyuu></character>
    <character id="2" type="main character in"><name>Eren</name><seiyuu id="10">Kaji Yuuki</seiyuu></character>
    <character id="3" type="secondary cast in"><name>Levi</name><seiyuu id="11">Kamiya Hiroshi</seiyuu></character>
  </characters>
  <episodes>
    <episode id="1001"><epno type="1">1</epno><airdate>2013-04-07</airdate>
      <title xml:lang="ja">二千年後の君へ</title>
      <title xml:lang="en">To You, in 2000 Years</title>
      <title xml:lang="x-jat">Nisennen Go no Kimi e</title>
      <summary>The Colossal Titan appears. http://anidb.net/ch5 [Eren] watches.</summary>
    </episode>
    <episode id="1002"><epno type="1">2</epno><airdate>2013-04-14</airdate>
      <title xml:lang="x-jat">Sono Hi</title>
    </episode>
    <episode id="1050"><epno type="2">S1</epno><airdate>2013-12-09</airdate>
      <title xml:lang="en">Ilse's Notebook</title>
    </episode>
  </episodes>
</anime>
"""

ANIME_200 = """<?xml version="1.0" encoding="UTF-8"?>
<anime id="200" restricted="false">
  <type>TV Series</type>
  <startdate>2017-04-01</startdate>
  <enddate>2017-06-17</enddate>
  <titles><title xml:lang="x-jat" type="main">Shingeki no Kyojin (2017)</title></titles>
  <creators><name id="1" type="Direction">Araki Tetsurou</name></creators>
  <description>Season two.</description>
  <ratings><permanent count="50">8.5</permanent></ratings>
  <picture>200.jpg</picture>
  <episodes>
    <episode id="2003"><epno type="1">3</epno><airdate>2017-04-15</airdate>
      <title xml:lang="en">Southwestward</title></episode>
  </episodes>
</anime>
"""

ANIME_210 = ANIME_200.replace('id="200"', 'id="210"').replace("200.jpg", "210.jpg").replace(
    "Southwestward", "Second cour")

ANIME_300 = """<?xml version="1.0" encoding="UTF-8"?>
<anime id="300" restricted="false">
  <type>Movie</type>
  <startdate>2016-08-26</startdate>
  <enddate>2016-08-26</enddate>
  <titles>
    <title xml:lang="x-jat" type="main">Kimi no Na wa.</title>
    <title xml:lang="en" type="official">Your Name.</title>
  </titles>
  <creators><name id="5" type="Direction">Shinkai Makoto</name><name id="6" type="Animation Work">CoMix Wave Films</name></creators>
  <description>Two strangers swap bodies.</description>
  <ratings><permanent count="10">8.9</permanent></ratings>
  <picture>300.jpg</picture>
</anime>
"""

ONGOING = ANIME_100.replace("<enddate>2013-09-29</enddate>", "")

MAPPING = """<?xml version="1.0" encoding="utf-8"?>
<anime-list>
  <anime anidbid="100" tvdbid="267440" defaulttvdbseason="1" episodeoffset=""><name>Shingeki no Kyojin</name></anime>
  <anime anidbid="200" tvdbid="267440" defaulttvdbseason="2" episodeoffset=""><name>S2</name></anime>
  <anime anidbid="210" tvdbid="267440" defaulttvdbseason="2" episodeoffset="12"><name>S2 part 2</name></anime>
  <anime anidbid="300" tvdbid="movie" defaulttvdbseason="1"><name>Kimi no Na wa.</name></anime>
</anime-list>
"""


class Response:
    def __init__(self, content, status=200):
        self.content = content
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} error", response=self)


class Session:
    """Answers like AniDB and GitHub would, from the fixtures, and records every request."""

    def __init__(self):
        self.calls = []
        self.anime = {100: ANIME_100, 200: ANIME_200, 210: ANIME_210, 300: ANIME_300}
        self.reply = None

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, dict(params or {})))
        if self.reply is not None:
            return Response(self.reply)
        if url == anidb.TITLES_URL:
            return Response(gzip.compress(TITLES.encode()))
        if url == seasons.MAPPING_URL:
            return Response(MAPPING.encode())
        return Response(gzip.compress(self.anime[int(params["aid"])].encode()))

    def anime_calls(self):
        return [params["aid"] for url, params in self.calls if url == anidb.API]


class Host:
    def __init__(self, folder, options=None):
        self.data_folder = Path(folder)
        self.options = options or {}
        self.memory = {}
        self.session = Session()
        self.waits = []
        self.language = "en"

    def wait(self, seconds):
        self.waits.append(seconds)


def item(kind="tv", season=1, episode=1):
    return SimpleNamespace(kind=kind, season=season, episode=episode)


class AniMatchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(temp.cleanup)
        self.folder = temp.name
        self.host = Host(self.folder)
        self.client = animematch.SOURCES["anidb"].client(self.host)

    def test_the_window_can_read_anidbs_state_and_clear_cached_anime_but_not_the_ban(self):
        self.client.anime(100)
        folder = Path(self.folder) / "anidb"
        (folder / "banned").write_text(str(time.time()), encoding="utf-8")
        status = json.loads(animematch.query("status", {}, self.host))
        self.assertEqual(status["animeCount"], 1)
        self.assertGreater(status["pausedFor"], 23 * 3600)
        self.assertGreater(status["cacheBytes"], 0)
        self.assertGreater(json.loads(animematch.query("clearCache", {}, self.host))["freed"], 0)
        self.assertEqual(json.loads(animematch.query("status", {}, self.host))["animeCount"], 0)
        self.assertNotIn("anime", self.host.memory.get("anidb", {}))
        self.assertTrue((folder / "banned").exists())
        self.assertEqual(animematch.query("nonsense", {}, self.host), "")

    def test_search_ranks_exact_titles_first_and_shows_the_chosen_language(self):
        results = self.client.search("tv", "attack on titan")
        self.assertEqual([result["id"] for result in results], [100, 200])
        self.assertEqual(results[0], {"id": 100, "name": "Attack on Titan", "original_name": "Shingeki no Kyojin"})
        self.assertEqual(self.client.search("tv", "Shingeki no Kyojin!")[0]["id"], 100)
        self.assertEqual([result["id"] for result in self.client.search("movie", "kimi na")], [300])
        self.assertEqual(self.client.search("movie", "Kimi no Na wa")[0]["title"], "Your Name.")
        romaji = animematch.SOURCES["anidb"].client(Host(self.folder, {"titleLanguage": "romaji"}))
        self.assertEqual(romaji.search("tv", "aot")[0]["name"], "Shingeki no Kyojin")
        japanese = animematch.SOURCES["anidb"].client(Host(self.folder, {"titleLanguage": "japanese"}))
        self.assertEqual(japanese.search("tv", "進撃の巨人")[0]["name"], "進撃の巨人")

    def test_the_title_dump_is_downloaded_once_a_day_after_the_shared_wait(self):
        self.client.search("tv", "titan")
        self.client.search("tv", "kimi")
        animematch.SOURCES["anidb"].client(Host(self.folder)).search("tv", "titan")
        self.assertEqual(self.host.session.calls, [(anidb.TITLES_URL, {})])
        self.assertEqual(self.host.waits, [2.5])

    def test_an_old_title_dump_is_kept_when_a_new_one_cannot_be_had(self):
        self.client.search("tv", "titan")
        stale = time.time() - 2 * cache.DAY
        for name in ("anime-titles.xml.gz", "anime-titles.attempt"):
            os.utime(Path(self.folder) / "anidb" / name, (stale, stale))
        host = Host(self.folder)
        host.session.reply = b"<html>Service unavailable</html>"
        self.assertEqual(animematch.SOURCES["anidb"].client(host).search("tv", "titan")[0]["id"], 100)
        self.assertEqual(len(host.session.calls), 1)

    def test_a_failed_first_title_download_is_retried_after_an_hour(self):
        calls = []
        self.host.session.get = lambda url, params=None, timeout=None: calls.append(url) or Response(b"Forbidden", 403)
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, "within the hour"):
                self.client.search("tv", "titan")
        self.assertEqual(calls, [anidb.TITLES_URL])
        attempt = Path(self.folder) / "anidb" / "anime-titles.attempt"
        over_an_hour = time.time() - cache.HOUR - 60
        os.utime(attempt, (over_an_hour, over_an_hour))
        host = Host(self.folder)
        self.assertEqual(animematch.SOURCES["anidb"].client(host).search("tv", "titan")[0]["id"], 100)
        self.assertEqual(host.session.calls, [(anidb.TITLES_URL, {})])

    def test_an_attempt_left_by_an_older_animematch_does_not_block_searching(self):
        attempt = Path(self.folder) / "anidb" / "anime-titles.attempt"
        attempt.parent.mkdir(parents=True)
        attempt.touch()
        self.assertEqual(self.client.search("tv", "titan")[0]["id"], 100)
        self.assertEqual(self.host.session.calls, [(anidb.TITLES_URL, {})])

    def test_an_anime_is_cached_and_not_asked_for_again(self):
        values, image = self.client.details(item(), {"id": 100})
        self.assertEqual(image, "https://cdn.anidb.net/images/main/100.jpg")
        fresh = Host(self.folder, {"mapSeasons": False})
        animematch.SOURCES["anidb"].client(fresh).details(item(episode=2), {"id": 100})
        self.assertEqual(self.host.session.anime_calls(), [100])
        self.assertEqual(fresh.session.anime_calls(), [])
        request = next(params for url, params in self.host.session.calls if url == anidb.API)
        self.assertEqual(request, {"request": "anime", "client": "animatch", "clientver": "1", "protover": 1, "aid": 100})
        self.assertTrue(all(seconds == 2.5 for seconds in self.host.waits))

    def test_a_saved_client_from_before_the_rename_uses_the_registered_one(self):
        for saved, expected in (("animematch", "animatch"), ("mine", "mine")):
            client = animematch.SOURCES["anidb"].client(Host(self.folder, {"client": saved}))
            self.assertEqual(client.client_name, expected)

    def test_a_finished_anime_is_kept_a_week_and_an_airing_one_a_day(self):
        self.host.session.anime[100] = ONGOING
        self.client.anime(100)
        path = Path(self.folder) / "anidb" / "anime" / "100.xml"
        two_days = time.time() - 2 * cache.DAY
        os.utime(path, (two_days, two_days))
        host = Host(self.folder)
        animematch.SOURCES["anidb"].client(host).anime(100)
        self.assertEqual(host.session.anime_calls(), [100])
        os.utime(path, (two_days, two_days))
        later = Host(self.folder)
        animematch.SOURCES["anidb"].client(later).anime(100)
        self.assertEqual(later.session.anime_calls(), [])

    def test_a_ban_stops_every_request_for_a_day(self):
        self.host.session.reply = b'<error code="555">Banned</error>'
        with self.assertRaisesRegex(ValueError, "banned"):
            self.client.anime(100)
        self.assertTrue((Path(self.folder) / "anidb" / "banned").is_file())
        host = Host(self.folder)
        with self.assertRaisesRegex(ValueError, "24 hours|about"):
            animematch.SOURCES["anidb"].client(host).search("tv", "titan")
        self.assertEqual(host.session.calls, [])
        yesterday = time.time() - cache.DAY - 60
        (Path(self.folder) / "anidb" / "banned").write_text(str(yesterday), encoding="utf-8")
        self.assertEqual(animematch.SOURCES["anidb"].client(host).search("tv", "titan")[0]["id"], 100)

    def test_an_unregistered_client_is_explained(self):
        host = Host(self.folder, {"client": "MyClient", "clientVersion": "3"})
        host.session.reply = gzip.compress(b'<error code="302">client version missing or invalid</error>')
        with self.assertRaisesRegex(ValueError, 'client "myclient" version 3 is not registered with AniDB'):
            animematch.SOURCES["anidb"].client(host).anime(100)
        self.assertEqual(host.session.calls[0][1]["client"], "myclient")

    def test_episode_details_with_custom_fields(self):
        values, _ = self.client.details(item(), {"id": 100, "name": "Attack on Titan"})
        self.assertEqual(values, {
            "title": "To You, in 2000 Years", "date": "2013-04-07", "description": "The Colossal Titan appears. Eren watches.",
            "series": "Attack on Titan", "series_year": "2013", "season": "1", "episode": "1", "episode_id": "S01E01",
            "genre": "Action, Dark fantasy", "studio": "Wit Studio", "directors": "Araki Tetsurou",
            "cast": "Kaji Yuuki; Kamiya Hiroshi", "viewer_score": "8.12", "anidb_id": "100", "anidb_rating": "8.12",
            "anime_type": "TV Series"})
        romaji = animematch.SOURCES["anidb"].client(Host(self.folder, {"titleLanguage": "romaji"}))
        romaji_values, _ = romaji.details(item(), {"id": 100})
        self.assertEqual((romaji_values["title"], romaji_values["series"]), ("Nisennen Go no Kimi e", "Shingeki no Kyojin"))
        fallback, _ = self.client.details(item(episode=2), {"id": 100})
        self.assertEqual((fallback["title"], fallback["description"]),
                         ("Sono Hi", "Humanity lives behind walls. Based on the manga by Isayama Hajime."))

    def test_season_zero_is_anidbs_specials(self):
        values, _ = self.client.details(item(season=0, episode=1), {"id": 100})
        self.assertEqual((values["title"], values["episode_id"]), ("Ilse's Notebook", "S00E01"))
        with self.assertRaisesRegex(LookupError, "no special S2"):
            self.client.details(item(season=0, episode=2), {"id": 100})

    def test_later_seasons_come_from_the_mapped_anidb_entry(self):
        values, image = self.client.details(item(season=2, episode=3), {"id": 100})
        self.assertEqual((values["title"], values["anidb_id"], values["series"], values["series_year"], values["episode_id"]),
                         ("Southwestward", "200", "Attack on Titan", "2013", "S02E03"))
        self.assertEqual(image, "https://cdn.anidb.net/images/main/200.jpg")
        later, _ = self.client.details(item(season=2, episode=15), {"id": 100})
        self.assertEqual((later["title"], later["anidb_id"]), ("Second cour", "210"))
        self.assertEqual(sum(url == seasons.MAPPING_URL for url, _ in self.host.session.calls), 1)
        unmapped = animematch.SOURCES["anidb"].client(Host(self.folder, {"mapSeasons": "false"}))
        with self.assertRaisesRegex(LookupError, "no episode 3"):
            unmapped.details(item(season=2, episode=3), {"id": 100})

    def test_movie_details(self):
        values, image = self.client.details(item("movie"), {"id": 300, "title": "Your Name."})
        self.assertEqual(values, {"title": "Your Name.", "date": "2016-08-26", "description": "Two strangers swap bodies.",
                                  "studio": "CoMix Wave Films", "directors": "Shinkai Makoto", "viewer_score": "8.90",
                                  "anidb_id": "300", "anidb_rating": "8.90", "anime_type": "Movie"})
        self.assertEqual(image, "https://cdn.anidb.net/images/main/300.jpg")

    def test_the_adapter_describes_the_anidb_provider_to_mediaflo(self):
        source = animematch.SOURCES["anidb"]
        self.assertIsInstance(self.client, anidb.AniDB)
        self.assertEqual((source.NAME, source.UNIQUE_ID, source.LOGO), ("AniDB", "anidb", "anidb.svg"))
        self.assertEqual(set(source.FIELDS), {"anidb_id", "anidb_rating", "anime_type"})
        self.assertIn("not affiliated with or endorsed by AniDB", source.ATTRIBUTION)
        self.assertLessEqual(len(source.ATTRIBUTION), 500)
        self.assertFalse(hasattr(animematch, "client"))

    def test_each_provider_keeps_its_caches_apart_in_the_shared_host(self):
        self.client.details(item(season=2, episode=3), {"id": 100})
        self.assertEqual(sorted(path.name for path in Path(self.folder).iterdir()), ["anidb", "anime-lists"])
        self.assertEqual(set(self.host.memory), {"anidb", "shared:anime-lists"})
        self.assertIn(200, self.host.memory["anidb"]["anime"])

    def test_posters_and_links(self):
        self.assertEqual(self.client.art_options("tv", 100, "poster"),
                         [{"file_path": "https://cdn.anidb.net/images/main/100.jpg", "label": "AniDB poster"}])
        self.assertEqual(self.client.art_options("tv", 100, "background"), [])
        self.assertEqual([option["file_path"][-7:] for option in self.client.poster_options(100, 2)], ["200.jpg", "100.jpg"])
        self.assertEqual(animematch.SOURCES["anidb"].title_url("tv", 100), "https://anidb.net/anime/100")
        self.assertEqual(self.client.search("tv", "attack on titan")[0]["poster_path"], "https://cdn.anidb.net/images/main/100.jpg")


if __name__ == "__main__":
    unittest.main()
