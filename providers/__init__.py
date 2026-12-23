"""AnimeMatch's metadata providers: a small registry and the Provider base class each one extends.

animematch.py loads this package as "animematch_providers" and offers every registered provider to MediaFlo as one of
the plugin's SOURCES (MediaFlo ID "animematch.<KEY>"). To add a source such as AniList, MyAnimeList, or Kitsu, write a
module here with a Provider subclass decorated with @register, import it at the end of this file, and follow that
provider's terms (rate limits, caching, attribution, logo rules) as providers/anidb.py does for AniDB.
"""

PROVIDERS = {}


def register(provider):
    PROVIDERS[provider.KEY] = provider
    return provider


def get(key):
    try:
        return PROVIDERS[key]
    except KeyError:
        raise ValueError(f"AnimeMatch has no provider called {key}.") from None


def switch(value):
    """A saved on/off option, which settings may hand back as text."""
    return value.strip().lower() in ("1", "true", "yes", "on") if isinstance(value, str) else bool(value)


class Provider:
    """A source of anime metadata, with the client methods MediaFlo calls on a metadata source.

    The class itself is the provider's entry in the adapter's SOURCES: its attributes describe it to MediaFlo, and
    client(host) makes the client. Subclasses implement search(), details(), and posters(); the artwork methods
    MediaFlo calls are built on posters(). details() raises LookupError when the episode is missing.

    MediaFlo shares the host's data_folder and memory among all of the plugin's sources, so each provider keeps its
    caches in folder (data_folder/<KEY>) and memory (host.memory[<KEY>])."""

    KEY = ""
    NAME = ""
    KINDS = ("tv", "movie")
    SITE = ""
    ATTRIBUTION = ""
    LOGO = ""
    LOGO_DARK = ""
    FIELDS = {}
    UNIQUE_ID = ""

    def __init__(self, host):
        self.host = host
        self.options = dict(getattr(host, "options", None) or {})
        language = str(self.option("titleLanguage", "english")).lower()
        self.language = language if language in ("english", "romaji", "japanese") else "english"
        self.map_seasons = switch(self.option("mapSeasons", True))

    @classmethod
    def client(cls, host):
        return cls(host)

    @property
    def folder(self):
        folder = self.host.data_folder / self.KEY
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    @property
    def memory(self):
        return self.host.memory.setdefault(self.KEY, {})

    def option(self, key, default):
        value = self.options.get(key, default)
        return default if value is None else value

    @staticmethod
    def title_url(kind, identifier):
        return ""

    def search(self, kind, query):
        raise NotImplementedError

    def details(self, item, result):
        raise NotImplementedError

    def posters(self, identifier, season=None):
        """Poster options, [{"file_path": url, "label": text}], for a title or one season of it."""
        return []

    def aired_episode(self, identifier, item):
        return None

    def artwork_options(self, kind, identifier, season=0, episode=0):
        return self.posters(identifier)

    def poster_options(self, series_id, season=None):
        return self.posters(series_id, season)

    def art_options(self, media, identifier, key):
        return self.posters(identifier) if key == "poster" else []


from . import anidb  # noqa: E402,F401  Registers the providers.
