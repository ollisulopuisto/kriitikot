import importlib.util
import sqlite3
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    'avengers_doomsday_repair',
    Path(__file__).parents[1] / 'scripts/repair_avengers_doomsday.py',
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def fixture():
    c = sqlite3.connect(':memory:')
    c.execute('PRAGMA foreign_keys = ON')
    c.executescript('''
    CREATE TABLE movies(
        id INTEGER PRIMARY KEY,
        title TEXT,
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
    INSERT INTO movies VALUES
        (393, 'Avengers: Doomsday', 1003596, 'tt21357150', 'https://img/p.jpg',
         'https://letterboxd.com/film/avengers-doomsday/',
         'https://www.nytleffaan.fi/elokuva/avengers-doomsday/'),
        (394, 'The Avengers: Doomsday', 1003596, 'tt21357150', 'https://img/p.jpg',
         NULL,
         'https://www.nytleffaan.fi/elokuva/theavengers-doomsday/');
    INSERT INTO reviews VALUES
        (1178, 393, 37, 7, 2, 'Episodi review', 'https://www.episodi.fi/elokuvat/avengers-doomsday/'),
        (1179, 394, 28, 8, 2, 'Muropaketti review', 'https://muropaketti.com/elokuvat/elokuva-arvostelut/arvio-kahden-tahden-avengers-doomsday-on-marvelin-heikoimpia-elokuvia/'),
        (1185, 393, 5, 4, 1, 'TS review', 'https://www.ts.fi/kulttuuri/7168241'),
        (1192, 393, 72, 10, 2, 'Kulttuuritoimitus review', 'https://kulttuuritoimitus.fi/kritiikit/kritiikit-elokuva/avengers-doomsday-on-korvia-vihlovan-raiskeen-tayttama-mahtipontinen-megaelokuva/');
    ''')
    c.commit()
    return c


def test_dry_run_apply_and_idempotency():
    c = fixture()
    before_reviews = c.execute('SELECT * FROM reviews ORDER BY id').fetchall()
    before_movies = c.execute('SELECT * FROM movies ORDER BY id').fetchall()

    assert module.repair(c) == [(1179, 394, 393)]
    assert c.execute('SELECT * FROM reviews ORDER BY id').fetchall() == before_reviews
    assert c.execute('SELECT * FROM movies ORDER BY id').fetchall() == before_movies

    assert module.repair(c, apply=True) == [(1179, 394, 393)]
    after_reviews = c.execute('SELECT * FROM reviews ORDER BY id').fetchall()
    assert len(after_reviews) == 4
    assert [r[1] for r in after_reviews] == [393, 393, 393, 393]
    # All non-movie_id fields preserved verbatim
    assert [(r[0], *r[2:]) for r in after_reviews] == [(r[0], *r[2:]) for r in before_reviews]

    after_movies = c.execute('SELECT * FROM movies ORDER BY id').fetchall()
    assert after_movies == [before_movies[0]]

    # Idempotent when run again
    assert module.repair(c, apply=True) == []
    assert c.execute('SELECT * FROM reviews ORDER BY id').fetchall() == after_reviews
    assert c.execute('SELECT * FROM movies ORDER BY id').fetchall() == after_movies


@pytest.mark.parametrize('change', [
    "UPDATE movies SET title='Other' WHERE id=393",
    "UPDATE movies SET tmdb_id=999 WHERE id=393",
    "UPDATE movies SET imdb_id='tt0000000' WHERE id=393",
    "UPDATE movies SET title='Other' WHERE id=394",
    "UPDATE movies SET tmdb_id=999 WHERE id=394",
    "UPDATE movies SET imdb_id='tt0000000' WHERE id=394",
    "UPDATE reviews SET source_url='other' WHERE id=1179",
    "UPDATE reviews SET movie_id=999 WHERE id=1179",
    "INSERT INTO reviews VALUES(999, 394, 99, 1, 3, 'Extra', 'https://example.com/extra')",
    "INSERT INTO reviews VALUES(999, 393, 28, 1, 3, 'Collision', 'https://example.com/collision')",
])
def test_changed_identity_or_conflict_aborts(change):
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
    c.execute("UPDATE reviews SET movie_id=393 WHERE id=1179")
    c.commit()
    with pytest.raises(ValueError):
        module.repair(c, apply=True)


def test_rejects_duplicate_movie_with_unreviewed_extra_row_only():
    c = fixture()
    c.execute("UPDATE reviews SET movie_id=393 WHERE id=1179")
    c.execute("INSERT INTO reviews VALUES(999, 394, 99, 1, 3, 'Extra', 'https://example.com/extra')")
    c.commit()
    with pytest.raises(ValueError):
        module.repair(c, apply=True)
