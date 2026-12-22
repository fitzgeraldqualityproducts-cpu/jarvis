"""Short 123 (2026-12-21, jumping on Titan) was thrown away as "unsupported": Titan's mass and radius were in the
NASA table the fact came from, but a table has no full stops, so the checker was never shown its rows."""
from studio import topics

ROWS = " ".join(f"Moon{i} (S/2004 S{i}) {100 + i}.7 0.{i:03d} {i + 3}.1" for i in range(150))
TABLE = ("Saturnian Satellite Fact Sheet Satellite Radius (km) Mass (10 20 kg) Density (kg/m 3 ) Mimas 198.2 0.379 1150 "
         "Titan 2575 1345.5 1882 Hyperion 135 0.056 544 " + ROWS)
CLAIM = "Titan's radius is 2,575 km and its mass is 1,345.5×10^20 kg."


def test_a_row_deep_in_a_table_is_shown_with_its_heading():
    deep = "Saturnian Satellite Fact Sheet " + ROWS + " Satellite Radius (km) Mass (10 20 kg) " + ROWS + \
        " Titan 2575 1345.5 1882 " + ROWS
    got = topics.excerpt(deep, CLAIM)
    assert "Titan 2575 1345.5" in got and "[table heading: radius (km) mass" in got.lower()
    assert len(got) < 3 * 300 + 3 * 200


def test_a_row_next_to_its_heading_is_shown():
    got = topics.excerpt(TABLE, CLAIM)
    assert "Titan 2575 1345.5" in got and "Radius (km)" in got


def test_a_long_sentence_is_shown_where_it_matches_not_from_its_start():
    text = "The planet has many features, " + "including clouds and storms and bands, " * 15 + "and a mean speed of 29.78 km/s. Short end here now."
    assert "29.78" in topics.excerpt(text, "Earth moves at 29.78 km/s.")


def test_short_sentences_come_out_as_before():
    page = "Welcome to the page about stars. The Sun's mean radius is 695,700 km. Contact us for more details."
    assert topics.excerpt(page, "The Sun's mean radius is about 695,700 km.") == "The Sun's mean radius is 695,700 km."
    assert topics.excerpt(page, "Bananas are yellow.") == ""
