"""Muropaketin tähtipoiminta: paljas "X/5"-alt-teksti ja tahdet-0.png.

Live-sivuston havainnot (2026-12-11):
- Uusin arvostelu käyttää alt-tekstiä "1/5" ilman "Arvosana:"-etuliitettä.
- Yhden tähden kuvatiedosto on nimeltään elokuva-arvostelu-tahdet-0.png;
  tiedosto elokuva-arvostelu-tahdet-1.png ei ole olemassa (404), ja
  tahdet-0.png näyttää yhden täytetyn tähden viidestä.
"""

import os
import sys

TEST_DIR = os.path.dirname(__file__)
sys.path.insert(0, os.path.abspath(os.path.join(TEST_DIR, '../src')))

from scrapers import MuropakettiScraper


REVIEW_URL = ('https://muropaketti.com/elokuvat/elokuva-arvostelut/'
              'arvostelu-testileffa/')

MOVIE_FACTS = ('<p><strong>Testileffa.</strong> Ohjaus: Testi Ohjaaja. '
               'Ensi-ilta: 5.12.2026</p>')

HEAD = ('<html><head><meta name="author" content="Testi Kriitikko" /></head>'
        '<body><h1>Arvostelu: Testileffa</h1>'
        '<div class="entry-content">' + MOVIE_FACTS)
TAIL = ('<p>Leipätekstiä arvostelusta, joka on tarpeeksi pitkä mukaan.</p>'
        '</div></body></html>')

TAHDET_0 = ('https://muropaketti.com/wp-content/uploads/2018/04/'
            'elokuva-arvostelu-tahdet-0.png')


def _rating(html: str):
    review = MuropakettiScraper().parse_html(html, REVIEW_URL)
    assert review is not None
    return review.rating_stars


def test_bare_alt_text_gives_rating():
    html = (HEAD + f'<img src="{TAHDET_0}" alt="1/5" />' + TAIL)
    assert _rating(html) == 1


def test_tahdet_zero_image_is_one_star():
    html = (HEAD + f'<img src="{TAHDET_0}" alt="" />' + TAIL)
    assert _rating(html) == 1


def test_prefixed_alt_still_wins():
    tahdet_4 = ('https://muropaketti.com/kuvat/arvostelu-tahdet-4.png')
    html = (HEAD + f'<img src="{tahdet_4}" alt="Arvosana: 4/5" />' + TAIL)
    assert _rating(html) == 4


def test_filename_rating_still_works():
    tahdet_4 = ('https://muropaketti.com/kuvat/arvostelu-tahdet-4.png')
    html = (HEAD + f'<img src="{tahdet_4}" alt="" />' + TAIL)
    assert _rating(html) == 4
