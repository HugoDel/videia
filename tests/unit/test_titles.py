# SPDX-License-Identifier: GPL-3.0-or-later
import json
from pathlib import Path

import pytest

from videia.core.media import parse_location, parse_probe
from videia.core.project import Clip, TimelineItem
from videia.core.titles import (
    NominatimGeocoder,
    TitleError,
    TitleStyle,
    drawtext_filters,
    escape_drawtext,
    find_font,
    format_date,
    place_name_from_address,
    title_items,
    title_lines,
)


def _clip(place: str | None = None, shot_at: str | None = None) -> Clip:
    return Clip(Path("a.mp4"), "h264", 320, 240, 25.0, 5.0, True, shot_at=shot_at, place=place)


def test_format_date_french_and_invalid() -> None:
    assert format_date("2026-07-14T10:22:11.000000Z") == "14 juillet 2026"
    assert format_date("2026-12-01") == "1er décembre 2026"
    assert format_date("n'importe quoi") is None
    assert format_date(None) is None


def test_title_lines_one_or_two_lines_and_empty() -> None:
    clip = _clip("Lyon, France", "2026-07-14T10:00:00Z")
    assert title_lines(clip, TitleStyle()) == ["Lyon, France · 14 juillet 2026"]
    assert title_lines(clip, TitleStyle(two_lines=True)) == ["Lyon, France", "14 juillet 2026"]
    assert title_lines(_clip(None, "2026-07-14T10:00:00Z"), TitleStyle()) == ["14 juillet 2026"]
    assert title_lines(_clip(), TitleStyle()) == []


def test_title_items_are_sequence_starts() -> None:
    tl = [
        TimelineItem(0, 0, 1),
        TimelineItem(0, 1, 2),
        TimelineItem(1, 0, 1),
        TimelineItem(0, 2, 3),
    ]
    assert title_items(tl) == [0, 2, 3]
    assert title_items([]) == []


def test_style_validation() -> None:
    with pytest.raises(TitleError):
        TitleStyle(position="ailleurs")
    with pytest.raises(TitleError):
        TitleStyle(duration=0)


def test_parse_location_iso6709() -> None:
    assert parse_location("+48.8584+002.2945/") == (48.8584, 2.2945)
    assert parse_location("-33.8688+151.2093+012.000/") == (-33.8688, 151.2093)
    assert parse_location("+95.0+002.0/") is None
    assert parse_location("rien") is None


def test_parse_probe_reads_date_and_gps_tags() -> None:
    data = json.dumps(
        {
            "streams": [{"codec_type": "video", "codec_name": "h264", "width": 2, "height": 2}],
            "format": {
                "duration": "1",
                "tags": {"creation_time": "2026-07-14T10:22:11Z", "location": "+45.76+004.84/"},
            },
        }
    )
    info = parse_probe(Path("a.mp4"), data)
    assert (info.shot_at, info.lat, info.lon) == ("2026-07-14T10:22:11Z", 45.76, 4.84)


def test_escape_drawtext_special_characters() -> None:
    assert escape_drawtext("Côte d'Azur") == "Côte d'\\\\\\''Azur"
    assert escape_drawtext("a:b") == "a\\:b"
    assert escape_drawtext("100%") == "100\\\\%"
    assert escape_drawtext("a\\b") == "a\\\\b"


def test_drawtext_filters_positions_and_lines() -> None:
    font = Path("/x/font.ttf")
    one = drawtext_filters(["Lyon"], TitleStyle("bottom-right"), 10, font)
    assert one.count("drawtext=") == 1 and "x=w-text_w-w*0.04" in one and "y=h-h*0.08" in one
    two = drawtext_filters(["A", "B"], TitleStyle("top-center", two_lines=True), 10, font)
    assert two.count("drawtext=") == 2 and "x=(w-text_w)/2" in two and "y=h*0.06+0*" in two
    short = drawtext_filters(["A"], TitleStyle(duration=5), 2.0, font)
    assert "between(t,0,2)" in short  # borné à la durée du plan
    win = drawtext_filters(["A"], TitleStyle(), 5, Path("C:/Windows/Fonts/arial.ttf"))
    assert "fontfile='C\\:/Windows/Fonts/arial.ttf'" in win


def test_place_name_from_address() -> None:
    assert place_name_from_address({"town": "Annecy", "country": "France"}) == "Annecy, France"
    assert place_name_from_address({"country": "France"}) == "France"
    assert place_name_from_address({}) is None


def test_nominatim_with_fake_fetch_and_failures() -> None:
    seen: list[str] = []

    def fetch(url: str) -> bytes:
        seen.append(url)
        return json.dumps({"address": {"city": "Lyon", "country": "France"}}).encode()

    assert NominatimGeocoder(fetch).reverse(45.76, 4.84) == "Lyon, France"
    assert "lat=45.76000" in seen[0] and "lon=4.84000" in seen[0]

    def boom(url: str) -> bytes:
        raise OSError("hors ligne")

    assert NominatimGeocoder(boom).reverse(1, 1) is None
    assert NominatimGeocoder(lambda u: b"pas du json").reverse(1, 1) is None


def test_find_font_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    f = tmp_path / "f.ttf"
    f.write_bytes(b"")
    monkeypatch.setenv("VIDEIA_FONT", str(f))
    assert find_font() == f
