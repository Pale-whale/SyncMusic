# SPDX-License-Identifier: GPL-3.0-or-later
"""The `featured_artists` sync setting: "Artist A feat. Artist B" goes under Artist A on the device.

A player that browses by artist lists such a credit as an artist of its own, and a stock iPod never falls back to
the album artist. The device gets the title "Song (feat. Artist B)" (`title`) or "Song" (`drop`); the library keeps
its tags.

- the album artist is the main artist wherever the credit names it (beets' ftintitle), so a band that is its own
  album artist ("Bread & Butter") stays whole;
- otherwise only feat., ft. and featuring split a credit : "&" may be part of a name;
- a title that already credits someone is left alone, and the credit goes before a version in brackets :
  "Song (feat. Artist B) (Radio Edit)".

The planner applies it to its copies of the tracks, so the plan, the manifest and the device agree.
"""

from __future__ import annotations

import re

from syncmusic.core.models import FeaturedArtists, MediaKind, Track, compact_tracks

# "feat." and its spellings: the only joiner that splits a credit without the album artist
_FEAT = r"(?:feat\.?|ft\.?|featuring)"
# between two names: a joining word or "&", ",", ";", " / " or " • " (Navidrome's joiner)
_JOIN = rf"(?:\s+(?:{_FEAT}|&|and|with|vs\.?|con|x)\s+|\s*[,;]\s+|\s+[/•]\s+)"
_SPLIT = re.compile(rf"(?P<main>.+?)\s+{_FEAT}\s+(?P<others>.+)", re.I)
_INNER_FEAT = re.compile(rf"\s+{_FEAT}\s+", re.I)
_TITLE_FEAT = re.compile(rf"(?:^|[\s(\[]){_FEAT}(?=[\s)\]]|$)", re.I)
# a version in brackets ("(Radio Edit)", "[Live]"):
_VERSION = re.compile(
    r"\s*[(\[][^)\]]*\b(?:a ?capp?ella|club|demo|edit|edition|extended|instrumental|live|mix|radio"
    r"|release|remaster(?:ed)?|remix|rmx|unreleased|version|vip)\b[^)\]]*[)\]]",
    re.I,
)


def split_credit(credit: str, main: str | None) -> tuple[str, str] | None:
    """(main artist, the others) of a credit that names more than one artist, else None. `main` (the album artist)
    is the main artist when the credit names it; the others keep their joiners, a feat. among them becomes "&"."""
    credit = credit.strip()
    main = (main or "").strip()
    if not credit or credit.casefold() == main.casefold():
        return None
    if main:
        m = re.fullmatch(
            rf"(?:(?P<before>.+?){_JOIN})??{re.escape(main)}(?:{_JOIN}(?P<after>.+))?", credit, re.I
        )
        if m and (m["before"] or m["after"]):
            others = " & ".join(p for p in (m["before"], m["after"]) if p)
            return main, _INNER_FEAT.sub(" & ", others)
    m = _SPLIT.fullmatch(credit)
    return (m["main"], _INNER_FEAT.sub(" & ", m["others"])) if m else None


def apply(track: Track, mode: FeaturedArtists) -> Track:
    """The track as a device with `featured_artists` = `mode` gets it; the same object when nothing changes."""
    if mode == "keep" or track.kind is not MediaKind.MUSIC or not track.artist:
        return track
    split = split_credit(track.artist, track.album_artist)
    if split is None:
        return track
    artist, others = split
    title = track.title
    if mode == "title" and not _TITLE_FEAT.search(title):
        version = _VERSION.search(title)
        at = version.start() if version else len(title)
        title = f"{title[:at]} (feat. {others}){title[at:]}".strip()
    out = track.model_copy(update={"artist": artist, "title": title})
    compact_tracks((out,))  # a pending plan keeps the copies: share one fields set
    return out
