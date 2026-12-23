"""Merge duplicate 'The Avengers: Doomsday' (394) into 'Avengers: Doomsday' (393).

Dry-run by default. Guarded, transactional, and idempotent. Preserves every
review row unchanged except movie_id on review 1179, then deletes movie 394.
"""

import argparse
import sqlite3

CANONICAL_ID = 393
CANONICAL_IDENTITY = ('Avengers: Doomsday', 1003596, 'tt21357150')
DUPLICATE_ID = 394
DUPLICATE_IDENTITY = ('The Avengers: Doomsday', 1003596, 'tt21357150')
REVIEW_ID = 1179
REVIEW_URL = (
    'https://muropaketti.com/elokuvat/elokuva-arvostelut/'
    'arvio-kahden-tahden-avengers-doomsday-on-marvelin-heikoimpia-elokuvia/'
)


def repair(connection, apply=False):
    columns = [row[1] for row in connection.execute('PRAGMA table_info(reviews)')]
    movie_id_index = columns.index('movie_id')
    connection.execute('BEGIN IMMEDIATE' if apply else 'BEGIN')
    try:
        before = connection.execute('SELECT * FROM reviews ORDER BY id').fetchall()
        target = connection.execute(
            'SELECT title, tmdb_id, imdb_id FROM movies WHERE id=?',
            (CANONICAL_ID,),
        ).fetchone()
        if target != CANONICAL_IDENTITY:
            raise ValueError(f'Canonical movie {CANONICAL_ID} identity changed: {target}')

        row = connection.execute(
            'SELECT id, movie_id, critic_id, source_url FROM reviews WHERE source_url=?',
            (REVIEW_URL,),
        ).fetchone()
        if not row or row[0] != REVIEW_ID:
            raise ValueError(f'Expected review {REVIEW_ID} for audited URL, got {row}')

        _, current_movie_id, critic_id, _ = row
        duplicate = connection.execute(
            'SELECT title, tmdb_id, imdb_id FROM movies WHERE id=?',
            (DUPLICATE_ID,),
        ).fetchone()

        if current_movie_id == CANONICAL_ID:
            if duplicate is not None:
                raise ValueError(
                    f'Review {REVIEW_ID} already moved to {CANONICAL_ID}, '
                    f'but duplicate movie {DUPLICATE_ID} still exists'
                )
            connection.rollback()
            return []

        if current_movie_id != DUPLICATE_ID:
            raise ValueError(
                f'Review {REVIEW_ID} has unexpected movie_id {current_movie_id}'
            )
        if duplicate != DUPLICATE_IDENTITY:
            raise ValueError(
                f'Duplicate movie {DUPLICATE_ID} identity changed: {duplicate}'
            )

        others = connection.execute(
            'SELECT id FROM reviews WHERE movie_id=? AND id!=?',
            (DUPLICATE_ID, REVIEW_ID),
        ).fetchall()
        if others:
            raise ValueError(
                f'Duplicate movie {DUPLICATE_ID} has additional reviews: {others}'
            )

        collision = connection.execute(
            'SELECT id FROM reviews WHERE movie_id=? AND critic_id=?',
            (CANONICAL_ID, critic_id),
        ).fetchone()
        if collision:
            raise ValueError(
                f'Conflicting critic {critic_id} review {collision[0]} on movie {CANONICAL_ID}'
            )

        if apply:
            connection.execute(
                'UPDATE reviews SET movie_id=? WHERE id=? AND movie_id=?',
                (CANONICAL_ID, REVIEW_ID, DUPLICATE_ID),
            )
            connection.execute('DELETE FROM movies WHERE id=?', (DUPLICATE_ID,))
            after = connection.execute('SELECT * FROM reviews ORDER BY id').fetchall()
            strip_movie = lambda rows: [
                tuple(v for i, v in enumerate(r) if i != movie_id_index) for r in rows
            ]
            if strip_movie(before) != strip_movie(after):
                raise ValueError('Review content or review count changed')
            if connection.execute('PRAGMA foreign_key_check').fetchall():
                raise ValueError('Foreign key integrity check failed')
            connection.commit()
        else:
            connection.rollback()
        return [(REVIEW_ID, DUPLICATE_ID, CANONICAL_ID)]
    except Exception:
        connection.rollback()
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', default='reviews.db')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    with sqlite3.connect(args.database) as db:
        changes = repair(db, args.apply)
        for change in changes:
            print(change)
    print('Applied' if args.apply else 'Dry run only')
