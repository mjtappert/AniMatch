"""Title normalization, choosing a title in the user's language, and searching a local title list."""

import re
import unicodedata

# Better kinds of title first: a provider's main and official titles win over synonyms and short forms.
TITLE_TYPES = {"main": 0, "official": 1, "syn": 2, "short": 3}


def normalize(text):
    """Casefolded, without accents or punctuation, and with single spaces, so "Shingeki no Kyojin!" finds "shingeki no
    kyojin"."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(character for character in text if not unicodedata.combining(character)).casefold()
    return " ".join(re.sub(r"[\W_]+", " ", text).split())


def pick_title(titles, language):
    """The title in `language` ("english", "romaji", or "japanese"), falling back to the main (romaji) title.
    `titles` are (type, language code, title) tuples, as in AniDB's lists."""
    main = next((text for kind, _, text in titles if kind == "main"), titles[0][2] if titles else "")
    wanted = {"english": "en", "japanese": "ja"}.get(language)
    if wanted:
        for kind in ("official", "syn"):
            found = next((text for title_kind, lang, text in titles if title_kind == kind and lang == wanted), "")
            if found:
                return found
    return main


class TitleIndex:
    """Every title of every anime in a list, normalized once and searched on this computer."""

    def __init__(self, titles):
        self.titles = titles
        self.entries = [(identifier, TITLE_TYPES.get(kind, 3), normalize(text))
                        for identifier, found in titles.items() for kind, _, text in found]

    def search(self, query, limit=10):
        """IDs of the anime whose titles best match `query`: exact titles first, then titles starting with it, then
        titles holding all of its words; better kinds of title and shorter titles win ties."""
        wanted = normalize(query)
        words = wanted.split()
        if not words:
            return []
        best = {}
        for identifier, rank, text in self.entries:
            if text == wanted:
                score = 3
            elif text.startswith(wanted):
                score = 2
            else:
                title_words = text.split()
                if not all(any(word.startswith(part) for word in title_words) for part in words):
                    continue
                score = 1
            key = (score, -rank, -len(text))
            if identifier not in best or key > best[identifier]:
                best[identifier] = key
        return sorted(best, key=lambda identifier: best[identifier], reverse=True)[:limit]
