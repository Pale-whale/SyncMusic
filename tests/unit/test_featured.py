# SPDX-License-Identifier: GPL-3.0-or-later
"""Featured artists out of a track's artist on the device (core/featured.py)."""

from __future__ import annotations

import pytest

from syncmusic.core import featured
from syncmusic.core.models import MediaKind
from tests.factories import track


@pytest.mark.parametrize(
    ("credit", "main", "split"),
    [
        ("Artist A feat. Artist B", "Artist A", ("Artist A", "Artist B")),
        ("Artist A ft Artist B & Artist C", "Artist A", ("Artist A", "Artist B & Artist C")),
        ("Artist A & Artist B", "Artist A", ("Artist A", "Artist B")),
        ("Artist A, Artist B feat. Artist C", "Artist A", ("Artist A", "Artist B & Artist C")),
        ("Artist B feat. Artist A", "Artist A", ("Artist A", "Artist B")),  # the album artist last
        ("Artist B, Artist A & Artist C", "Artist A", ("Artist A", "Artist B & Artist C")),
        ("Artist A • Artist B", "artist a", ("artist a", "Artist B")),  # Navidrome's joiner
        ("Bread & Butter", "Bread & Butter", None),  # a band that is its own album artist
        ("Bread & Butter feat. Artist B", "Bread & Butter", ("Bread & Butter", "Artist B")),
        # an album artist the credit does not name, or none: only feat. splits
        ("Artist A feat. Artist B", "Various Artists", ("Artist A", "Artist B")),
        ("Artist A feat. Artist B", None, ("Artist A", "Artist B")),
        ("Bread & Butter", None, None),  # without the album artist, & belongs to the name
        ("Artist Andersen", "Artist A", None),  # a name that only starts like the album artist
        ("The Band Experience", "Band", None),  # or only holds it
        ("", "Artist A", None),
    ],
)
def test_split_credit(credit, main, split):
    assert featured.split_credit(credit, main) == split


def _song(artist: str, title: str = "Song", **kw):
    return track("1", artist=artist, title=title, album_artist="Artist A", **kw)


def test_the_others_go_into_the_title_before_a_version():
    t = featured.apply(_song("Artist A feat. Artist B"), "title")
    assert (t.artist, t.title, t.album_artist) == ("Artist A", "Song (feat. Artist B)", "Artist A")
    t = featured.apply(_song("Artist A feat. Artist B", "Song (Radio Edit)"), "title")
    assert t.title == "Song (feat. Artist B) (Radio Edit)"
    t = featured.apply(_song("Artist A & Artist B", "Song [Live at Home]"), "title")
    assert t.title == "Song (feat. Artist B) [Live at Home]"
    # a title that already credits someone is left as it is
    t = featured.apply(_song("Artist A feat. Artist B", "Song (ft. Artist B)"), "title")
    assert (t.artist, t.title) == ("Artist A", "Song (ft. Artist B)")


def test_drop_keep_and_what_is_left_alone():
    t = featured.apply(_song("Artist A feat. Artist B", "Song (Remix)"), "drop")
    assert (t.artist, t.title) == ("Artist A", "Song (Remix)")
    credited = _song("Artist A feat. Artist B")
    alone = _song("Artist A")
    episode = _song("Artist A feat. Artist B", kind=MediaKind.PODCAST)
    assert featured.apply(credited, "keep") is credited
    assert featured.apply(alone, "title") is alone
    assert featured.apply(episode, "title") is episode
    # the library's track is never changed in place
    featured.apply(credited, "title")
    assert (credited.artist, credited.title) == ("Artist A feat. Artist B", "Song")
