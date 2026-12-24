import importlib.util
import sqlite3
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    'tmdb_duplicates_repair',
    Path(__file__).parents[1] / 'scripts/repair_tmdb_duplicates.py',
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def fixture():
    c = sqlite3.connect(':memory:')
    c.execute('PRAGMA foreign_keys = ON')
    c.executescript('''
    CREATE TABLE movies(
        id INTEGER PRIMARY KEY,
        title TEXT NOT NULL,
        created_at DATETIME,
        updated_at DATETIME,
        published_date DATETIME,
        tmdb_id INTEGER,
        imdb_id TEXT,
        poster_url TEXT,
        letterboxd_url TEXT,
        nytleffaan_url TEXT
    );
    CREATE TABLE reviews(
        id INTEGER PRIMARY KEY,
        movie_id INTEGER NOT NULL REFERENCES movies(id),
        critic_id INTEGER NOT NULL,
        publication_id INTEGER NOT NULL,
        rating_stars INTEGER,
        review_text TEXT,
        source_url TEXT NOT NULL UNIQUE,
        UNIQUE(movie_id, critic_id)
    );
    INSERT INTO movies(id, title, tmdb_id, imdb_id, poster_url, letterboxd_url, nytleffaan_url) VALUES
        (292, 'The Ice Tower', 1143440, 'tt28171985', 'https://img/ice.jpg', 'https://letterboxd.com/film/the-ice-tower/', 'https://www.nytleffaan.fi/elokuva/theicetower/'),
        (299, 'Ice Tower', 1143440, 'tt28171985', 'https://img/ice.jpg', NULL, 'https://www.nytleffaan.fi/elokuva/icetower2026/'),
        (15, 'Black Phone 2', 1197137, NULL, 'https://img/bp2.jpg', 'https://letterboxd.com/film/black-phone-2/', 'https://nytleffaan.fi/elokuva/blackphone2/'),
        (58, 'The Black Phone 2', 1197137, NULL, 'https://img/bp2b.jpg', 'https://letterboxd.com/film/the-black-phone-2/', 'https://www.nytleffaan.fi/elokuva/theblackphone2/'),
        (155, 'Goat: Kaikkien aikojen paras', 1297842, NULL, 'https://img/goat.jpg', NULL, 'https://www.nytleffaan.fi/elokuva/goat-kaikkienaikojenparas/'),
        (158, 'Goat', 1297842, NULL, 'https://img/goat.jpg', 'https://letterboxd.com/film/goat-2026/', 'https://www.nytleffaan.fi/elokuva/goat/'),
        (224, 'Pieni Amélie', 682012, NULL, 'https://img/little.jpg', NULL, 'https://www.nytleffaan.fi/elokuva/pieniamélie/'),
        (257, 'Amélie', 682012, NULL, 'https://img/little.jpg', NULL, 'https://www.nytleffaan.fi/elokuva/amélie2026/'),
        (188, 'Kappale kauneinta Suomea\u2009–\u2009The Beauty of Errors', 1503771, NULL, 'https://img/kks.jpg', NULL, 'https://www.nytleffaan.fi/elokuva/kappalekauneintasuomea-thebeautyoferrors/'),
        (318, 'La Grazia', 1503771, 'tt31995671', 'https://img/kks.jpg', 'https://letterboxd.com/film/la-grazia/', 'https://www.nytleffaan.fi/elokuva/lagrazia2026/'),
        (336, 'Nälkäpeli', 1300968, 'tt32558705', 'https://img/hg2026.jpg', NULL, 'https://www.nytleffaan.fi/elokuva/nalkapeli/'),
        (366, 'Nälkäpeli: Elonkorjuun sarastus', 1300968, 'tt32558705', 'https://img/hg2026b.jpg', NULL, 'https://www.nytleffaan.fi/elokuva/nalkapeli-elonkorjuunsarastus/');
    INSERT INTO reviews VALUES
        (917, 292, 55, 11, 4, 'Ice Tower 1', 'https://example.com/ice1'),
        (931, 299, 36, 10, 4, 'Ice Tower 2', 'https://kulttuuritoimitus.fi/kirjoittaja/eija-niskanen/marion-cotillard-on-hyytava-lumikuningatar-arviossa-ice-tower/'),
        (58, 15, 3, 1, 3, 'BP2 1', 'https://example.com/bp2-1'),
        (136, 58, 21, 7, 2, 'BP2 2', 'https://www.episodi.fi/elokuvat/the-black-phone-2/'),
        (424, 155, 17, 1, 2, 'Goat 1', 'https://example.com/goat1'),
        (437, 158, 41, 2, 3, 'Goat 2', 'https://www.ksml.fi/paikalliset/9234639'),
        (690, 224, 49, 7, 4, 'Little Amélie', 'https://example.com/little'),
        (799, 257, 37, 7, 4, 'Amélie 25v', 'https://www.episodi.fi/elokuvat/amelie-25-vuotisjuhla/'),
        (561, 188, 10, 5, 4, 'KKS', 'https://example.com/kks'),
        (992, 318, 24, 7, 4, 'La Grazia', 'https://example.com/lagrazia'),
        (1044, 336, 37, 7, 3, 'Tämä arvio on julkaistu alun perin marraskuussa 2014', 'https://www.episodi.fi/elokuvat/nalkapeli-matkijanarhi-osa-1/'),
        (1045, 336, 24, 7, 4, 'Tämä arvio on julkaistu alun perin maaliskuussa 2012', 'https://www.episodi.fi/elokuvat/nalkapeli/'),
        (1113, 366, 38, 7, 4, 'Sunrise', 'https://example.com/sunrise');
    ''')
    c.commit()
    return c


def test_dry_run_apply_and_idempotency():
    c = fixture()
    before_reviews = c.execute('SELECT * FROM reviews ORDER BY id').fetchall()
    before_movies = c.execute('SELECT * FROM movies ORDER BY id').fetchall()

    dry = module.repair(c, apply=False)
    assert len(dry) == 6
    assert c.execute('SELECT * FROM reviews ORDER BY id').fetchall() == before_reviews
    assert c.execute('SELECT * FROM movies ORDER BY id').fetchall() == before_movies

    applied = module.repair(c, apply=True)
    assert applied == dry

    after_reviews = c.execute('SELECT * FROM reviews ORDER BY id').fetchall()
    assert len(after_reviews) == len(before_reviews)
    # Every non-movie_id column across every review is identical.
    assert [(r[0], *r[2:]) for r in after_reviews] == [(r[0], *r[2:]) for r in before_reviews]

    # Duplicates deleted, 1 split movie added -> net -2 movies.
    after_movies = c.execute('SELECT id FROM movies ORDER BY id').fetchall()
    assert len(after_movies) == len(before_movies) - 2
    assert c.execute('SELECT id FROM movies WHERE id IN (299, 58, 158)').fetchall() == []

    # Check merged review links.
    rev_movie = dict(c.execute('SELECT id, movie_id FROM reviews').fetchall())
    assert rev_movie[931] == 292
    assert rev_movie[136] == 15
    assert rev_movie[437] == 155
    assert rev_movie[1045] == 336

    # Check carried-over Goat letterboxd_url.
    goat_lb = c.execute('SELECT letterboxd_url FROM movies WHERE id=155').fetchone()[0]
    assert goat_lb == 'https://letterboxd.com/film/goat-2026/'

    # Check mismatched metadata corrections.
    assert c.execute(
        'SELECT tmdb_id, imdb_id, poster_url FROM movies WHERE id=257'
    ).fetchone() == (194, 'tt0211915', None)
    assert c.execute(
        'SELECT tmdb_id, imdb_id, poster_url FROM movies WHERE id=318'
    ).fetchone() == (1397364, 'tt31995671', None)
    assert c.execute(
        'SELECT tmdb_id, imdb_id, poster_url FROM movies WHERE id=336'
    ).fetchone() == (70160, 'tt1392170', None)

    # Check unrelated films untouched.
    assert c.execute('SELECT tmdb_id FROM movies WHERE id=224').fetchone()[0] == 682012
    assert c.execute('SELECT tmdb_id FROM movies WHERE id=188').fetchone()[0] == 1503771
    assert c.execute('SELECT tmdb_id, imdb_id FROM movies WHERE id=366').fetchone() == (1300968, 'tt32558705')

    # Check split Mockingjay Part 1 row.
    mj_id = rev_movie[1044]
    assert mj_id != 336
    assert c.execute(
        'SELECT title, tmdb_id, imdb_id, poster_url FROM movies WHERE id=?',
        (mj_id,),
    ).fetchone() == ('Nälkäpeli – Matkijanärhi, osa 1', 131631, 'tt1951265', None)

    # No duplicate tmdb_id values remain.
    dupes = c.execute(
        'SELECT tmdb_id FROM movies WHERE tmdb_id IS NOT NULL GROUP BY tmdb_id HAVING COUNT(*) > 1'
    ).fetchall()
    assert dupes == []

    # Idempotent re-run makes no changes.
    assert module.repair(c, apply=True) == []
    assert c.execute('SELECT * FROM reviews ORDER BY id').fetchall() == after_reviews


@pytest.mark.parametrize('change', [
    "UPDATE movies SET title='Other' WHERE id=292",
    "UPDATE movies SET tmdb_id=999 WHERE id=299",
    "UPDATE reviews SET source_url='other' WHERE id=931",
    "INSERT INTO reviews VALUES(999, 299, 99, 1, 3, 'Extra', 'https://example.com/extra-ice')",
    "INSERT INTO reviews VALUES(999, 292, 36, 1, 3, 'Collision', 'https://example.com/col-ice')",
    "UPDATE movies SET title='Other' WHERE id=15",
    "UPDATE movies SET title='Other' WHERE id=158",
    "UPDATE movies SET letterboxd_url='https://other' WHERE id=155",
    "UPDATE movies SET title='Other' WHERE id=257",
    "UPDATE movies SET tmdb_id=999 WHERE id=257",
    "UPDATE movies SET title='Other' WHERE id=318",
    "UPDATE movies SET imdb_id='tt0000000' WHERE id=318",
    "UPDATE movies SET title='Other' WHERE id=336",
    "UPDATE movies SET tmdb_id=999 WHERE id=336",
    "UPDATE reviews SET source_url='other' WHERE id=1044",
    "UPDATE reviews SET source_url='other' WHERE id=1045",
])
def test_changed_identity_or_conflict_aborts_atomically(change):
    c = fixture()
    c.execute('PRAGMA foreign_keys = OFF')
    c.execute(change)
    c.commit()
    before_reviews = c.execute('SELECT * FROM reviews ORDER BY id').fetchall()
    before_movies = c.execute('SELECT * FROM movies ORDER BY id').fetchall()

    with pytest.raises(ValueError):
        module.repair(c, apply=True)

    assert c.execute('SELECT * FROM reviews ORDER BY id').fetchall() == before_reviews
    assert c.execute('SELECT * FROM movies ORDER BY id').fetchall() == before_movies


def test_rejects_remaining_duplicate_movie_after_move():
    c = fixture()
    c.execute('UPDATE reviews SET movie_id=292 WHERE id=931')
    c.commit()
    with pytest.raises(ValueError):
        module.repair(c, apply=True)


def test_rejects_conflicting_existing_mockingjay_title():
    c = fixture()
    c.execute(
        "INSERT INTO movies(id, title, tmdb_id, imdb_id) VALUES(500, 'Nälkäpeli – Matkijanärhi, osa 1', 999, 'tt000')"
    )
    c.commit()
    with pytest.raises(ValueError):
        module.repair(c, apply=True)
