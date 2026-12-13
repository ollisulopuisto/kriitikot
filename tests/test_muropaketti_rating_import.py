"""Regression for #142: a published review must not fail every discovery batch."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import discovery_importer
from discovery_importer import DiscoveryImporter
from models import Base, Critic, Movie, Publication, Review
from scrapers import MuropakettiScraper


URL = ('https://muropaketti.com/elokuvat/elokuva-arvostelut/'
       'the-man-with-the-bag/')  # Offline fixture URL, never requested.
STAR_IMAGE = '/wp-content/uploads/2018/04/elokuva-arvostelu-tahdet-0.png'


@pytest.mark.parametrize(
    ('attribute', 'image', 'alt', 'expected'),
    [pytest.param('src', STAR_IMAGE, '1/5', 1, id='reported-one-star-markup')]
    + [pytest.param(attribute, STAR_IMAGE, '', 1, id=f'{attribute}-filename-fallback')
       for attribute in ('src', 'data-src')]
    + [pytest.param('src', '/rating.png', f'{stars}/5', stars, id=f'bare-alt-{stars}')
       for stars in range(1, 6)]
    + [pytest.param('src', '/rating.png', f'{stars}/5', None, id=f'invalid-alt-{stars}')
       for stars in (0, 6)],
)
def test_muropaketti_rating_reaches_discovery_admission(monkeypatch, attribute, image, alt, expected):
    html = (
        '<meta name="author" content="Example Critic">'
        '<article class="content__wrapper"><div class="entry-content">'
        '<p><strong>The Man with the Bag</strong> Ensi-ilta: 5.12.2026</p>'
        f'<img {attribute}="{image}" alt="{alt}">'
        '</div></article>'
    )

    def get_fixture(url, **kwargs):
        assert url == URL
        return SimpleNamespace(text=html, raise_for_status=lambda: None)

    monkeypatch.setattr(discovery_importer.requests, 'get', get_fixture)
    engine = create_engine('sqlite://')
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(Publication(name='Muropaketti', short_name='muropaketti'))
        session.commit()
        importer = DiscoveryImporter.__new__(DiscoveryImporter)
        importer.session = session
        importer.source_failures = {}
        importer.metadata_fetcher = None
        importer.scrapers = {'muropaketti': MuropakettiScraper()}
        importer.meta_scraper = SimpleNamespace(discover_new_reviews=lambda *_: [
            {'title': 'The Man with the Bag', 'url': URL},
        ])
        metadata_calls = []
        monkeypatch.setattr(discovery_importer, 'backfill_movie_metadata',
                            lambda movie, _: metadata_calls.append(movie.title) or [])

        imported = importer.import_discovered_reviews('muropaketti')
        assert importer.source_failures == {'muropaketti': int(expected is None)}
        if expected is None:
            assert imported == 0
            assert session.query(Movie).count() == session.query(Critic).count() == 0
            assert session.query(Review).count() == 0
            assert metadata_calls == []
        else:
            assert imported == 1
            saved = session.query(Review).one()
            assert (saved.source_url, saved.rating_stars, saved.is_published) == (URL, expected, 1)
            assert saved.movie.title == 'The Man with the Bag'
            assert saved.critic.name == 'Example Critic'
            assert metadata_calls == ['The Man with the Bag']
