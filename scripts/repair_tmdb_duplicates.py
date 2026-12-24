"""Merge three duplicate-TMDB pairs and fix three mismatched TMDB entries.

Dry-run by default. Guarded, transactional, and idempotent. Preserves every
review row unchanged except movie_id on moved reviews.

Merges (same film, same TMDB ID, no critic collisions):
  - 299 'Ice Tower' -> 292 'The Ice Tower' (2025, tmdb=1143440)
  - 58  'The Black Phone 2' -> 15 'Black Phone 2' (2025, tmdb=1197137)
  - 158 'Goat' -> 155 'Goat: Kaikkien aikojen paras' (2026, tmdb=1297842)

Mismatched TMDB metadata fixes (different films sharing a TMDB ID):
  - 257 'Amélie' (2001): tmdb 682012 -> 194, imdb tt0211915, clear poster_url
  - 318 'La Grazia' (2025): tmdb 1503771 -> 1397364, clear poster_url
  - 336 'Nälkäpeli' (2012): tmdb 1300968 -> 70160, imdb tt1392170, clear poster_url;
    split review 1044 into new movie 'Nälkäpeli – Matkijanärhi, osa 1' (2014,
    tmdb=131631, imdb=tt1951265).
"""

import argparse
import sqlite3

MERGES = (
    {
        'canonical_id': 292,
        'canonical_identity': ('The Ice Tower', 1143440, 'tt28171985'),
        'duplicate_id': 299,
        'duplicate_identity': ('Ice Tower', 1143440, 'tt28171985'),
        'review_id': 931,
        'review_url': (
            'https://kulttuuritoimitus.fi/kirjoittaja/eija-niskanen/'
            'marion-cotillard-on-hyytava-lumikuningatar-arviossa-ice-tower/'
        ),
        'carry_letterboxd': None,
    },
    {
        'canonical_id': 15,
        'canonical_identity': ('Black Phone 2', 1197137, None),
        'duplicate_id': 58,
        'duplicate_identity': ('The Black Phone 2', 1197137, None),
        'review_id': 136,
        'review_url': 'https://www.episodi.fi/elokuvat/the-black-phone-2/',
        'carry_letterboxd': None,
    },
    {
        'canonical_id': 155,
        'canonical_identity': ('Goat: Kaikkien aikojen paras', 1297842, None),
        'duplicate_id': 158,
        'duplicate_identity': ('Goat', 1297842, None),
        'review_id': 437,
        'review_url': 'https://www.ksml.fi/paikalliset/9234639',
        'carry_letterboxd': 'https://letterboxd.com/film/goat-2026/',
    },
)

METADATA_FIXES = (
    {
        'movie_id': 257,
        'title': 'Amélie',
        'old_ids': (682012, None),
        'new_ids': (194, 'tt0211915'),
    },
    {
        'movie_id': 318,
        'title': 'La Grazia',
        'old_ids': (1503771, 'tt31995671'),
        'new_ids': (1397364, 'tt31995671'),
    },
)

HG_2012_ID = 336
HG_2012_TITLE = 'Nälkäpeli'
HG_2012_OLD_IDS = (1300968, 'tt32558705')
HG_2012_NEW_IDS = (70160, 'tt1392170')
HG_2012_REVIEW_ID = 1045
HG_2012_REVIEW_URL = 'https://www.episodi.fi/elokuvat/nalkapeli/'

HG_2014_TITLE = 'Nälkäpeli – Matkijanärhi, osa 1'
HG_2014_NEW_IDS = (131631, 'tt1951265')
HG_2014_REVIEW_ID = 1044
HG_2014_REVIEW_URL = 'https://www.episodi.fi/elokuvat/nalkapeli-matkijanarhi-osa-1/'


def _apply_merge(connection, spec, apply, changes):
    canonical_id = spec['canonical_id']
    duplicate_id = spec['duplicate_id']
    review_id = spec['review_id']
    carry_lb = spec['carry_letterboxd']

    target = connection.execute(
        'SELECT title, tmdb_id, imdb_id FROM movies WHERE id=?',
        (canonical_id,),
    ).fetchone()
    if target != spec['canonical_identity']:
        raise ValueError(f'Canonical movie {canonical_id} identity changed: {target}')

    row = connection.execute(
        'SELECT id, movie_id, critic_id FROM reviews WHERE source_url=?',
        (spec['review_url'],),
    ).fetchone()
    if not row or row[0] != review_id:
        raise ValueError(f'Expected review {review_id} for {spec["review_url"]}, got {row}')

    _, current_movie_id, critic_id = row
    duplicate = connection.execute(
        'SELECT title, tmdb_id, imdb_id FROM movies WHERE id=?',
        (duplicate_id,),
    ).fetchone()

    if current_movie_id == canonical_id:
        if duplicate is not None:
            raise ValueError(
                f'Review {review_id} already moved to {canonical_id}, '
                f'but duplicate movie {duplicate_id} still exists'
            )
        if carry_lb is not None:
            cur_lb = connection.execute(
                'SELECT letterboxd_url FROM movies WHERE id=?',
                (canonical_id,),
            ).fetchone()[0]
            if cur_lb != carry_lb:
                raise ValueError(
                    f'Expected carried letterboxd_url {carry_lb!r} on {canonical_id}, got {cur_lb!r}'
                )
        return

    if current_movie_id != duplicate_id:
        raise ValueError(f'Review {review_id} has unexpected movie_id {current_movie_id}')
    if duplicate != spec['duplicate_identity']:
        raise ValueError(f'Duplicate movie {duplicate_id} identity changed: {duplicate}')

    others = connection.execute(
        'SELECT id FROM reviews WHERE movie_id=? AND id!=?',
        (duplicate_id, review_id),
    ).fetchall()
    if others:
        raise ValueError(f'Duplicate movie {duplicate_id} has additional reviews: {others}')

    collision = connection.execute(
        'SELECT id FROM reviews WHERE movie_id=? AND critic_id=?',
        (canonical_id, critic_id),
    ).fetchone()
    if collision:
        raise ValueError(
            f'Conflicting critic {critic_id} review {collision[0]} on movie {canonical_id}'
        )

    if carry_lb is not None:
        canonical_lb = connection.execute(
            'SELECT letterboxd_url FROM movies WHERE id=?',
            (canonical_id,),
        ).fetchone()[0]
        dup_lb = connection.execute(
            'SELECT letterboxd_url FROM movies WHERE id=?',
            (duplicate_id,),
        ).fetchone()[0]
        if canonical_lb is not None:
            raise ValueError(
                f'Canonical movie {canonical_id} already has letterboxd_url: {canonical_lb!r}'
            )
        if dup_lb != carry_lb:
            raise ValueError(
                f'Duplicate movie {duplicate_id} letterboxd_url changed: {dup_lb!r}'
            )

    if apply:
        if carry_lb is not None:
            connection.execute(
                'UPDATE movies SET letterboxd_url=?, updated_at=CURRENT_TIMESTAMP WHERE id=?',
                (carry_lb, canonical_id),
            )
        connection.execute(
            'UPDATE reviews SET movie_id=? WHERE id=? AND movie_id=?',
            (canonical_id, review_id, duplicate_id),
        )
        connection.execute('DELETE FROM movies WHERE id=?', (duplicate_id,))
    changes.append(('merge', review_id, duplicate_id, canonical_id))


def _apply_metadata_fix(connection, spec, apply, changes):
    movie_id = spec['movie_id']
    row = connection.execute(
        'SELECT title, tmdb_id, imdb_id FROM movies WHERE id=?',
        (movie_id,),
    ).fetchone()
    if not row or row[0] != spec['title']:
        raise ValueError(f'Movie {movie_id} identity changed: {row}')
    current_ids = (row[1], row[2])
    if current_ids == spec['new_ids']:
        return
    if current_ids != spec['old_ids']:
        raise ValueError(
            f'Movie {movie_id} metadata changed: expected {spec["old_ids"]}, got {current_ids}'
        )
    if apply:
        connection.execute(
            'UPDATE movies SET tmdb_id=?, imdb_id=?, poster_url=NULL, updated_at=CURRENT_TIMESTAMP WHERE id=?',
            (spec['new_ids'][0], spec['new_ids'][1], movie_id),
        )
    changes.append(('metadata', movie_id, spec['old_ids'], spec['new_ids']))


def _apply_hunger_games_split(connection, apply, changes):
    m336 = connection.execute(
        'SELECT title, tmdb_id, imdb_id FROM movies WHERE id=?',
        (HG_2012_ID,),
    ).fetchone()
    if not m336 or m336[0] != HG_2012_TITLE:
        raise ValueError(f'Movie {HG_2012_ID} identity changed: {m336}')

    r2012 = connection.execute(
        'SELECT id, movie_id FROM reviews WHERE source_url=?',
        (HG_2012_REVIEW_URL,),
    ).fetchone()
    if not r2012 or r2012 != (HG_2012_REVIEW_ID, HG_2012_ID):
        raise ValueError(f'Expected review {HG_2012_REVIEW_ID} on {HG_2012_ID}, got {r2012}')

    r2014 = connection.execute(
        'SELECT id, movie_id FROM reviews WHERE source_url=?',
        (HG_2014_REVIEW_URL,),
    ).fetchone()
    if not r2014 or r2014[0] != HG_2014_REVIEW_ID:
        raise ValueError(f'Expected review {HG_2014_REVIEW_ID}, got {r2014}')

    current_ids = (m336[1], m336[2])
    if r2014[1] != HG_2012_ID:
        split_movie = connection.execute(
            'SELECT title, tmdb_id, imdb_id FROM movies WHERE id=?',
            (r2014[1],),
        ).fetchone()
        if split_movie != (HG_2014_TITLE, *HG_2014_NEW_IDS):
            raise ValueError(
                f'Review {HG_2014_REVIEW_ID} moved to unexpected movie {r2014[1]}: {split_movie}'
            )
        if current_ids != HG_2012_NEW_IDS:
            raise ValueError(
                f'Movie {HG_2012_ID} metadata mismatch after split: {current_ids}'
            )
        return

    if current_ids != HG_2012_OLD_IDS:
        raise ValueError(
            f'Movie {HG_2012_ID} metadata changed: expected {HG_2012_OLD_IDS}, got {current_ids}'
        )

    existing = connection.execute(
        'SELECT id, title, tmdb_id FROM movies WHERE title=? OR tmdb_id=?',
        (HG_2014_TITLE, HG_2014_NEW_IDS[0]),
    ).fetchall()
    if existing:
        raise ValueError(f'Conflicting movie already exists for split: {existing}')

    if apply:
        connection.execute(
            'UPDATE movies SET tmdb_id=?, imdb_id=?, poster_url=NULL, updated_at=CURRENT_TIMESTAMP WHERE id=?',
            (HG_2012_NEW_IDS[0], HG_2012_NEW_IDS[1], HG_2012_ID),
        )
        cur = connection.execute(
            '''INSERT INTO movies(
                title, created_at, updated_at, published_date,
                tmdb_id, imdb_id, poster_url, letterboxd_url, nytleffaan_url
            ) VALUES (?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, NULL, ?, ?, NULL, NULL, NULL)''',
            (HG_2014_TITLE, HG_2014_NEW_IDS[0], HG_2014_NEW_IDS[1]),
        )
        new_movie_id = cur.lastrowid
        connection.execute(
            'UPDATE reviews SET movie_id=? WHERE id=? AND movie_id=?',
            (new_movie_id, HG_2014_REVIEW_ID, HG_2012_ID),
        )
    changes.append(('split', HG_2014_REVIEW_ID, HG_2012_ID, HG_2014_TITLE))


def repair(connection, apply=False):
    columns = [row[1] for row in connection.execute('PRAGMA table_info(reviews)')]
    movie_id_index = columns.index('movie_id')
    changes = []
    connection.execute('BEGIN IMMEDIATE' if apply else 'BEGIN')
    try:
        before = connection.execute('SELECT * FROM reviews ORDER BY id').fetchall()
        for spec in MERGES:
            _apply_merge(connection, spec, apply, changes)
        for spec in METADATA_FIXES:
            _apply_metadata_fix(connection, spec, apply, changes)
        _apply_hunger_games_split(connection, apply, changes)

        if apply:
            after = connection.execute('SELECT * FROM reviews ORDER BY id').fetchall()

            def strip_movie(rows):
                return [
                    tuple(v for i, v in enumerate(r) if i != movie_id_index)
                    for r in rows
                ]

            if strip_movie(before) != strip_movie(after):
                raise ValueError('Review content or review count changed')
            if connection.execute('PRAGMA foreign_key_check').fetchall():
                raise ValueError('Foreign key integrity check failed')
            connection.commit()
        else:
            connection.rollback()
        return changes
    except Exception:
        connection.rollback()
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', default='reviews.db')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    with sqlite3.connect(args.database) as db:
        for change in repair(db, args.apply):
            print(change)
    print('Applied' if args.apply else 'Dry run only')
