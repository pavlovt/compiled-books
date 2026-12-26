# Databases

The Bookmarks API from Chapter 16 keeps its data in a dict and loses it on every restart. This chapter gives it a database. It starts with the lowest layer, the standard library's `sqlite3` module and the DB-API that every Python driver follows, then moves to **SQLAlchemy**, the toolkit almost every Python backend uses: models, sessions, queries, relationships, loading strategies and the N+1 problem, transactions, and the async API that FastAPI needs. It ends with schema migrations in **Alembic** and a session per request in the API.

All output in this chapter comes from CPython 3.15.2 with SQLAlchemy 2.1.10, Alembic 1.20.1, asyncpg 0.32, aiosqlite 0.22 and PostgreSQL 17.5. The SQL that SQLAlchemy logs is real, but long lines are wrapped to fit the page, with continuation lines indented by four spaces, and the timings in brackets change on every run.

## The DB-API and `sqlite3`

**PEP 249**, the Python Database API 2.0, is the interface that almost every synchronous driver implements: `sqlite3` (standard library), psycopg for PostgreSQL, mysqlclient, and others. A module exposes `connect()`, which returns a **connection**; a connection gives **cursors**, which run statements and fetch rows; and the connection commits or rolls back. `sqlite3` adds `con.execute()` as a shortcut that creates the cursor for you. An in-memory database is enough to try it:

```python
>>> import sqlite3
>>> con = sqlite3.connect(":memory:")
>>> con.execute("""
...     create table bookmarks (
...         id integer primary key,
...         url text not null unique,
...         title text not null
...     )""")
<sqlite3.Cursor object at 0x00000246301DA640>
>>> sqlite3.paramstyle
'qmark'
>>> rows = [("https://docs.python.org/3/", "Python docs"),
...         ("https://peps.python.org/", "PEPs")]
>>> ins = "insert into bookmarks (url, title) values (?, ?)"
>>> con.executemany(ins, rows)
<sqlite3.Cursor object at 0x00000246301DA640>
>>> con.commit()
>>> cur = con.execute("select id, title from bookmarks")
>>> cur.fetchall()
[(1, 'Python docs'), (2, 'PEPs')]
>>> sql = "select url from bookmarks where id = :id"
>>> con.execute(sql, {"id": 2}).fetchone()
('https://peps.python.org/',)
```

Values never go into the SQL string. You write a **placeholder** and pass the values separately, as a tuple for `?` or a dict for `:name`; the driver sends them to the database apart from the statement text. `paramstyle` says which placeholders a driver uses, and they differ: `sqlite3` takes `?` and `:name`, psycopg takes `%s` and `%(name)s`, and asyncpg (not a DB-API driver) takes `$1`. Rows come back as tuples, from `fetchone()`, `fetchmany(n)`, `fetchall()`, or by iterating over the cursor.

The reason for placeholders is **SQL injection**. Build the statement with an f-string and the data becomes part of the SQL:

```python
>>> title = "x' or '1'='1"
>>> sql = f"select id from bookmarks where title = '{title}'"
>>> con.execute(sql).fetchall()
[(1,), (2,)]
>>> sql = "select id from bookmarks where title = ?"
>>> con.execute(sql, (title,)).fetchall()
[]
```

The f-string version matched every row, because the quote in the input closed the string literal and the rest became a condition. With a placeholder, the same input is just a title that no row has. The rule has no exceptions for "trusted" values; the only things you may format into SQL are identifiers you chose yourself, such as a column name picked from a fixed list.

Setting `row_factory` changes what rows look like. `sqlite3.Row` allows access by name as well as by position:

```python
>>> con.row_factory = sqlite3.Row
>>> row = con.execute("select * from bookmarks").fetchone()
>>> row["title"], row.keys()
('Python docs', ['id', 'url', 'title'])
>>> tuple(row)
(1, 'https://docs.python.org/3/', 'Python docs')
```

A connection is a context manager, but not the kind you might expect. `with con:` wraps a **transaction**: it commits if the block succeeds and rolls back if it raises. It does **not** close the connection:

```python
>>> try:
...     with con:
...         con.execute(ins, ("https://pypi.org", "PyPI"))
...         con.execute(ins, ("https://pypi.org", "Again"))
... except sqlite3.IntegrityError as e:
...     print(e)
...
<sqlite3.Cursor object at 0x0000017418B6AEC0>
UNIQUE constraint failed: bookmarks.url
>>> sql = "select count(*) from bookmarks"
>>> con.execute(sql).fetchone()[0]
2
>>> con.execute("select 1").fetchone()[0]
1
>>> con.close()
```

The second insert broke the unique constraint, so the first one was rolled back too: still two rows. After the `with` block the connection still works, which is why `select 1` succeeds. To close it at the end of a block, use `contextlib.closing(sqlite3.connect(...))`, or call `close()` in a `finally`.

`sqlite3` is a good fit for scripts, tools and local caches: the database is one file, there is no server, and SQLite handles far more data than most scripts produce. It has one transaction quirk: by default (the "legacy" mode, `con.autocommit == sqlite3.LEGACY_TRANSACTION_CONTROL`) the module opens a transaction implicitly before `INSERT`, `UPDATE` and `DELETE`, but not before `SELECT`. Since Python 3.12, `sqlite3.connect(path, autocommit=False)` gives the PEP 249 behaviour instead: always in a transaction, until `commit()` or `rollback()`.

> **Coming from JS/TS.** Node 22.5 added `node:sqlite`, and `better-sqlite3` has long been the popular choice; both are synchronous, like `sqlite3`. The `?` placeholders are the same, and node-postgres uses `$1` like asyncpg. Tagged template helpers (`` sql`... ${x}` ``) in libraries such as postgres.js turn interpolations into parameters automatically; a Python f-string never does, and t-strings (Chapter 2) can, but only with a library that accepts them.

## Why SQLAlchemy

Raw DB-API code is fine for a handful of queries. In an application, you soon want more: one API across databases, a connection pool, SQL built from composable Python expressions instead of string concatenation, rows mapped to typed objects, and changes tracked and written back in one transaction. **SQLAlchemy** provides all of it in two layers:

- **Core** is the SQL toolkit: an `Engine` that owns a connection pool and a **dialect** (how to talk to PostgreSQL, SQLite, MySQL and so on), `Table` and `Column` objects, and expression functions such as `select()`, `insert()`, `update()` and `delete()` that compile to the right SQL for the dialect.
- **ORM** sits on top: you declare classes, SQLAlchemy maps them to tables, and a `Session` loads objects, tracks their changes and flushes them as SQL.

You can use Core alone, and many projects do for reporting and bulk jobs. This chapter uses the ORM, whose queries are written with the same `select()`, so the Core knowledge comes along. Everything here is **2.0 style**, the API that SQLAlchemy 2.0 introduced and 2.1 continues: `select()` with `session.execute()` or `session.scalars()`, and typed `Mapped[...]` attributes. Older tutorials use `session.query(Model).filter(...)`, which still works but is the legacy API.

**SQLModel**, by the author of FastAPI, is a thin layer over SQLAlchemy and Pydantic: one class is both the table and the validation model. It saves code in small CRUD apps. This book uses plain SQLAlchemy instead, for three reasons: the API models and the table models diverge as soon as an app grows (input, output and storage need different fields, as Chapter 16 showed), SQLModel lags behind SQLAlchemy's own features and documentation, and every SQLModel query is SQLAlchemy anyway, so you need to know SQLAlchemy to debug it.

> **Coming from JS/TS.** SQLAlchemy Core is closest to **Drizzle** or Kysely: SQL-shaped, typed query builders. The ORM is closest to **TypeORM** or MikroORM in data-mapper mode: entity classes, an entity manager with a unit of work and an identity map (MikroORM's model was in fact inspired by Doctrine and SQLAlchemy). **Prisma** is a different design: a schema file generates a client, and each call is one query, with no session tracking changes. The migrations workflow at the end of the chapter compares with `prisma migrate` and `drizzle-kit`.

Install the packages with uv. `sqlalchemy[asyncio]` adds `greenlet`, which the async API needs; asyncpg is the PostgreSQL driver and aiosqlite the SQLite one for tests:

```bash
uv add "sqlalchemy[asyncio]" asyncpg alembic
uv add --dev aiosqlite
```

## Declaring models

A model is a class with a `__tablename__` and typed attributes. Here are the bookmarks with their owners and tags, in a file `orm.py` (the Pydantic models of Chapter 16 already live in `models.py`, and keeping the two apart avoids two classes called `Bookmark` in one module):

```python
from datetime import datetime

from sqlalchemy import (
    Column, DateTime, ForeignKey, MetaData, String, Table,
    UniqueConstraint, func,
)
from sqlalchemy.orm import (
    DeclarativeBase, Mapped, mapped_column, relationship,
)

NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


bookmark_tags = Table(
    "bookmark_tags",
    Base.metadata,
    Column("bookmark_id", ForeignKey("bookmarks.id"),
           primary_key=True),
    Column("tag_id", ForeignKey("tags.id"),
           primary_key=True),
)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(
        String(254), unique=True)
    bookmarks: Mapped[list[Bookmark]] = relationship(
        back_populates="owner")


class Bookmark(Base):
    __tablename__ = "bookmarks"
    __table_args__ = (UniqueConstraint("owner_id", "url"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(String(2048))
    title: Mapped[str] = mapped_column(String(200))
    notes: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())
    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"))
    owner: Mapped[User] = relationship(
        back_populates="bookmarks")
    tags: Mapped[list[Tag]] = relationship(
        secondary=bookmark_tags, back_populates="bookmarks")


class Tag(Base):
    __tablename__ = "tags"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(
        String(50), unique=True)
    bookmarks: Mapped[list[Bookmark]] = relationship(
        secondary=bookmark_tags, back_populates="tags")
```

What each piece does:

- **`Mapped[T]`** declares a mapped attribute and its Python type. SQLAlchemy derives the column type from it (`int` gives `INTEGER`, `str` gives `VARCHAR`, `datetime` gives `DATETIME`) and the nullability: `Mapped[str]` is `NOT NULL`, `Mapped[str | None]` allows `NULL`. A bare annotation such as `notes` is a complete column definition.
- **`mapped_column()`** adds what the annotation can't say: a primary key, a length (`String(200)`), `unique=True`, `index=True`, a `ForeignKey`, a Python-side `default=` or a database-side `server_default=`. `func.now()` renders as `now()` on PostgreSQL and `CURRENT_TIMESTAMP` on SQLite. `DateTime(timezone=True)` maps to PostgreSQL's `timestamptz`; use it for every timestamp.
- **`relationship()`** declares an object link, not a column. `owner_id` is the foreign key column, and `owner` and `User.bookmarks` are the two ends of the same one-to-many link; `back_populates` names the other end so that setting one side updates the other in memory. The list type makes `bookmarks` a collection; the plain type makes `owner` a single object.
- **Many-to-many** needs an association table with two foreign keys, here a Core `Table`, because it has no columns of its own worth a class. `secondary=` tells both relationships to go through it. If the link had its own data (when a tag was added, by whom), you would map it as a class instead, the "association object" pattern. Note that these foreign keys omit `ondelete="CASCADE"`: deleting through the ORM (`session.delete(bookmark)`) cleans up `bookmark_tags` rows first, whereas a bulk `delete(Bookmark)` or deleting a `User` on PostgreSQL fails with a foreign-key violation unless you add `ondelete="CASCADE"`.
- **`NAMING`** gives every constraint a predictable name. Without it, PostgreSQL invents names for unique and foreign-key constraints, and a later migration that has to drop one doesn't know what it's called.

The classes refer to each other before they are defined: `User` mentions `Bookmark` in an annotation. Since Python 3.14, annotations are evaluated lazily (Chapter 9): SQLAlchemy's `__init_subclass__` inspects them when `class User` finishes executing (using PEP 649 forward-ref support) and defers resolving relationship target names until `configure_mappers()` runs on first use, after the module has finished executing, so no quotes are needed. On Python 3.13 the same file fails at import with `NameError: name 'Bookmark' is not defined`, which is why older code writes `Mapped[list["Bookmark"]]` or starts with `from __future__ import annotations`.

Chapter 10 said that ORMs use class-creation hooks. `DeclarativeBase` uses **`__init_subclass__`**: when the `class Bookmark(Base)` statement finishes, the hook reads the annotations and `mapped_column()` calls, builds a `Table` in `Base.metadata` and replaces the attributes with descriptors that track changes. It also has a small metaclass, which only intercepts attributes assigned to the class after it was created (`DeclarativeBaseNoMeta` leaves it out), and the class is marked with `typing.dataclass_transform`, which is how pyright knows the constructor's keyword arguments:

```python
>>> from orm import Base, Bookmark, Tag, User
>>> type(Base).__name__
'DeclarativeAttributeIntercept'
>>> Bookmark.__table__.c.keys()
['id', 'url', 'title', 'notes', 'created_at', 'owner_id']
>>> Bookmark.__table__.c.notes.nullable
True
>>> Bookmark.__table__.c.title.type
String(length=200)
>>> Bookmark("https://example.com")
TypeError: __init__() takes 1 positional argument but 2 were
    given
>>> b = Bookmark(url="https://example.com", title="Example")
>>> b.id, b.notes, b.tags
(None, None, [])
```

The generated constructor takes keyword arguments only. A new object has no `id` until the database assigns one, and its collections start as empty lists.

## Engine, session and seeing the SQL

`create_engine(url)` creates an **Engine**: the dialect, the driver and a connection pool. It connects lazily, on first use. The URL has the form `dialect+driver://user:password@host:port/database`; `sqlite://` with no path is an in-memory database. `Base.metadata.create_all(engine)` issues `CREATE TABLE` for every table that doesn't exist yet, which is handy in examples and tests; a real application uses migrations instead.

To see the SQL that SQLAlchemy sends, turn on the `sqlalchemy.engine` logger at `INFO`. `create_engine(url, echo=True)` does the same with a handler of its own that prefixes every line with a timestamp, the level and the logger's name; the examples here use plain `logging` so that only the SQL appears:

```python
>>> import logging, sys
>>> from sqlalchemy import create_engine
>>> engine = create_engine("sqlite://")
>>> Base.metadata.create_all(engine)
>>> logging.basicConfig(stream=sys.stdout,
...                     format="%(message)s")
>>> log = logging.getLogger("sqlalchemy.engine")
```

A **Session** is the ORM's unit of work. You add objects to it, change them, and it writes everything to the database in one transaction when you call `commit()`. Some data to work with, built as an object graph and added in one call:

```python
>>> from sqlalchemy.orm import Session
>>> session = Session(engine)
>>> names = ("python", "docs", "db")
>>> python, docs, db = [Tag(name=n) for n in names]
>>> ann = User(email="ann@example.com", bookmarks=[
...     Bookmark(url="https://docs.python.org/3/",
...              title="Python docs", tags=[python, docs]),
...     Bookmark(url="https://peps.python.org/",
...              title="PEPs", tags=[python]),
...     Bookmark(url="https://www.sqlalchemy.org/",
...              title="SQLAlchemy", tags=[python, db]),
... ])
>>> bob = User(email="bob@example.com", bookmarks=[
...     Bookmark(url="https://www.postgresql.org/docs/",
...              title="PostgreSQL docs", tags=[db, docs]),
... ])
>>> session.add_all([ann, bob])
>>> len(session.new)
9
>>> session.commit()
```

`add_all` received two users, but the session holds nine new objects: adding an object **cascades** along its relationships, so the bookmarks and tags came along. On `commit()` the session sorts them by dependency (users and tags before bookmarks, bookmarks before the association rows), inserts them, fills in the generated keys, and commits.

Now with logging on, one more bookmark with a new tag:

```python
>>> log.setLevel(logging.INFO)
>>> web = Tag(name="web")
>>> ann.bookmarks.append(Bookmark(
...     url="https://fastapi.tiangolo.com/", title="FastAPI",
...     tags=[python, web]))
BEGIN (implicit)
SELECT users.id, users.email
FROM users
WHERE users.id = ?
[generated in 0.00022s] (1,)
SELECT bookmarks.id, bookmarks.url, bookmarks.title,
    bookmarks.notes, bookmarks.created_at, bookmarks.owner_id
FROM bookmarks
WHERE ? = bookmarks.owner_id
[generated in 0.00007s] (1,)
>>> session.commit()
INSERT INTO tags (name) VALUES (?)
[generated in 0.00007s] ('web',)
INSERT INTO bookmarks (url, title, notes, owner_id) VALUES
    (?, ?, ?, ?) RETURNING id, created_at
[generated in 0.00006s] ('https://fastapi.tiangolo.com/',
    'FastAPI', None, 1)
SELECT tags.id, tags.name
FROM tags
WHERE tags.id = ?
[generated in 0.00006s] (1,)
INSERT INTO bookmark_tags (bookmark_id, tag_id) VALUES (?, ?)
[cached since 0.005179s ago] [(5, 1), (5, 4)]
COMMIT
```

Reading `ann.bookmarks` began a transaction and ran two queries: one to reload `ann`, whose attributes the previous commit had expired (more on that below), and one to load her bookmarks so the new one could be appended. The commit inserted the new tag, then the bookmark (`RETURNING` brings back the generated `id` and the server-side `created_at`), reloaded the expired `python` tag to learn its ID, and inserted both association rows with one `executemany`. The `[generated in ...]` note means SQLAlchemy compiled the statement for the first time; later runs of the same statement say `[cached since ...]`, because compiled SQL is cached. One detail of the logging: SQLAlchemy checks the level when a connection is checked out of the pool, so a change of level takes effect from the next transaction.

The order of the inserts is the session's, not yours, so don't expect the IDs to follow the order of the code:

```python
>>> log.setLevel(logging.WARNING)
>>> from sqlalchemy import select
>>> stmt = (select(Bookmark.id, Bookmark.title)
...         .order_by(Bookmark.id))
>>> for row in session.execute(stmt):
...     print(*row)
...
1 Python docs
2 PostgreSQL docs
3 PEPs
4 SQLAlchemy
5 FastAPI
```

## Querying with `select()`

`select()` builds a statement; nothing runs until a session executes it. `print(stmt)` shows the SQL with placeholders in SQLAlchemy's generic style:

```python
>>> stmt = (select(Bookmark)
...         .where(Bookmark.title.startswith("P"))
...         .order_by(Bookmark.title))
>>> print(stmt)
SELECT bookmarks.id, bookmarks.url, bookmarks.title,
    bookmarks.notes, bookmarks.created_at, bookmarks.owner_id
FROM bookmarks
WHERE (bookmarks.title LIKE :title_1 || '%') ORDER BY
    bookmarks.title
>>> [b.title for b in session.scalars(stmt)]
['PEPs', 'PostgreSQL docs', 'Python docs']
>>> session.scalars(stmt).first().url
'https://peps.python.org/'
```

Column attributes on the class (`Bookmark.title`) are SQL expressions: `==`, `<`, `!=`, `&`, `|` and `~` build conditions, and methods such as `startswith`, `contains`, `in_`, `is_(None)`, `like` and `between` cover the rest. `.where(a, b)` with several conditions means `AND`; use `or_(a, b)` for `OR`. Results come back through a few methods, and choosing the right one is most of the API:

| Call | Returns |
|---|---|
| `session.scalars(stmt)` | first column of each row: model objects for `select(Model)` |
| `session.execute(stmt)` | `Row` objects, tuples with named fields |
| `session.scalar(stmt)` | first column of the first row, or `None` |
| `.all()`, `.first()` | a list; the first item or `None` |
| `.one()`, `.one_or_none()` | exactly one row, or raise |
| `session.get(Model, pk)` | one object by primary key, or `None` |

`one()` is the assertive version: it raises when there is no row or more than one, which is what you want when "exactly one" is part of your logic:

```python
>>> stmt = select(Bookmark).where(Bookmark.url == "nope")
>>> print(session.scalars(stmt).one_or_none())
None
>>> session.scalars(stmt).one()
sqlalchemy.exc.NoResultFound: No row was found when one was
    required
```

Selecting columns instead of a model gives rows. A `join` follows a relationship, so you don't repeat the foreign key condition:

```python
>>> stmt = (select(User.email, Bookmark.title)
...         .join(User.bookmarks)
...         .order_by(Bookmark.id))
>>> rows = session.execute(stmt).all()
>>> rows[0]
('ann@example.com', 'Python docs')
>>> rows[0].email, rows[0][1]
('ann@example.com', 'Python docs')
```

Many-to-many filters work the same way, either by joining through the association table or with `any()`, which renders an `EXISTS` subquery. Aggregates come from `func`, which turns any attribute access into an SQL function call:

```python
>>> stmt = (select(Bookmark.title)
...         .join(Bookmark.tags)
...         .where(Tag.name == "docs"))
>>> session.scalars(stmt).all()
['Python docs', 'PostgreSQL docs']
>>> stmt = select(Bookmark.title).where(
...     Bookmark.tags.any(Tag.name == "db"))
>>> session.scalars(stmt).all()
['PostgreSQL docs', 'SQLAlchemy']
>>> from sqlalchemy import func
>>> stmt = (select(Tag.name, func.count())
...         .join(Tag.bookmarks)
...         .group_by(Tag.name)
...         .order_by(func.count().desc(), Tag.name))
>>> session.execute(stmt).all()
[('python', 4), ('db', 2), ('docs', 2), ('web', 1)]
```

## Updating and deleting

To change a row, change the object. The session notices, and the next flush writes only the changed columns:

```python
>>> session.commit()
>>> log.setLevel(logging.INFO)
>>> b = session.get(Bookmark, 3)
BEGIN (implicit)
SELECT bookmarks.id, bookmarks.url, bookmarks.title,
    bookmarks.notes, bookmarks.created_at, bookmarks.owner_id
FROM bookmarks
WHERE bookmarks.id = ?
[generated in 0.00006s] (3,)
>>> session.get(Bookmark, 3) is b
True
>>> b.title = "PEP index"
>>> session.dirty
IdentitySet([<orm.Bookmark object at 0x000001741D504DD0>])
>>> session.commit()
UPDATE bookmarks SET title=? WHERE bookmarks.id = ?
[generated in 0.00007s] ('PEP index', 3)
COMMIT
```

The second `get` emitted no SQL and returned the same object. The session keeps an **identity map**: one object per primary key per session, so two parts of your code that load the same row share one object and see each other's changes.

For many rows at once, `update()` and `delete()` statements run directly, without loading objects; the `RETURNING id` lets the session update any matching objects it already holds. `session.delete(obj)` marks one loaded object for deletion; at the flush, the session first loads its tags and deletes the matching `bookmark_tags` rows, then the bookmark itself:

```python
>>> from sqlalchemy import update
>>> stmt = (update(Bookmark)
...         .where(Bookmark.url.contains("python.org"))
...         .values(notes="official"))
>>> session.execute(stmt).rowcount
BEGIN (implicit)
UPDATE bookmarks SET notes=? WHERE (bookmarks.url LIKE '%' ||
    ? || '%') RETURNING id
[generated in 0.00006s] ('official', 'python.org')
2
>>> log.setLevel(logging.WARNING)
>>> session.delete(session.get(Bookmark, 2))
>>> session.commit()
```

After every `commit()`, the session **expires** all the objects it holds: their attributes are discarded, and the next access reloads them in a new transaction. The point is that a commit ends the transaction, and other connections may have changed the rows since. That is why reading `ann.bookmarks` earlier began with a query that reloaded `ann`. It is harmless in synchronous code and a problem in async code, as you will see below. `Session(engine, expire_on_commit=False)` turns it off.

## Relationships and the N+1 problem

Relationship attributes load **lazily** by default: the first access to `b.tags` runs a query for that one bookmark. In a loop, that is one query for the list and one more per item, the **N+1 problem**:

```python
>>> log.setLevel(logging.INFO)
>>> session.close()
>>> for b in session.scalars(select(Bookmark)):
...     print(b.title, [t.name for t in b.tags])
...
BEGIN (implicit)
SELECT bookmarks.id, bookmarks.url, bookmarks.title,
    bookmarks.notes, bookmarks.created_at, bookmarks.owner_id
FROM bookmarks
[generated in 0.00005s] ()
SELECT tags.id, tags.name
FROM tags, bookmark_tags
WHERE ? = bookmark_tags.bookmark_id AND tags.id =
    bookmark_tags.tag_id
[cached since 0.00296s ago] (1,)
Python docs ['python', 'docs']
SELECT tags.id, tags.name
FROM tags, bookmark_tags
WHERE ? = bookmark_tags.bookmark_id AND tags.id =
    bookmark_tags.tag_id
[cached since 0.00322s ago] (3,)
PEP index ['python']
SELECT tags.id, tags.name
FROM tags, bookmark_tags
WHERE ? = bookmark_tags.bookmark_id AND tags.id =
    bookmark_tags.tag_id
[cached since 0.003448s ago] (4,)
SQLAlchemy ['python', 'db']
SELECT tags.id, tags.name
FROM tags, bookmark_tags
WHERE ? = bookmark_tags.bookmark_id AND tags.id =
    bookmark_tags.tag_id
[cached since 0.003667s ago] (5,)
FastAPI ['python', 'web']
```

`session.close()` releases the connection and empties the identity map, so the loop starts with nothing loaded. With four bookmarks, the loop ran five queries. With 500, it runs 501, each a network round trip on a real server. Nothing in the Python code looks wrong, which is why the SQL log is worth reading while you develop.

The fix is to say up front what you will need. **`selectinload`** loads the collection for all the rows in one extra query with `IN`:

```python
>>> from sqlalchemy.orm import selectinload, joinedload
>>> session.close()
ROLLBACK
>>> stmt = (select(Bookmark)
...         .options(selectinload(Bookmark.tags)))
>>> for b in session.scalars(stmt):
...     print(b.title, [t.name for t in b.tags])
...
BEGIN (implicit)
SELECT bookmarks.id, bookmarks.url, bookmarks.title,
    bookmarks.notes, bookmarks.created_at, bookmarks.owner_id
FROM bookmarks
[generated in 0.00005s] ()
SELECT bookmark_tags.bookmark_id, tags.id, tags.name
FROM bookmark_tags JOIN tags ON tags.id =
    bookmark_tags.tag_id
WHERE bookmark_tags.bookmark_id IN (?, ?, ?, ?)
[generated in 0.00009s] (1, 3, 4, 5)
Python docs ['python', 'docs']
PEP index ['python']
SQLAlchemy ['python', 'db']
FastAPI ['python', 'web']
```

**`joinedload`** fetches everything in a single query with a `LEFT OUTER JOIN`. A joined collection repeats each bookmark once per tag, so SQLAlchemy insists that you de-duplicate the result with `unique()`:

```python
>>> session.close()
ROLLBACK
>>> stmt = (select(Bookmark)
...         .options(joinedload(Bookmark.tags)))
>>> session.scalars(stmt).all()
BEGIN (implicit)
SELECT bookmarks.id, bookmarks.url, bookmarks.title,
    bookmarks.notes, bookmarks.created_at,
    bookmarks.owner_id, tags_1.id AS id_1, tags_1.name
FROM bookmarks LEFT OUTER JOIN (bookmark_tags AS
    bookmark_tags_1 JOIN tags AS tags_1 ON tags_1.id =
    bookmark_tags_1.tag_id) ON bookmarks.id =
    bookmark_tags_1.bookmark_id
[generated in 0.00006s] ()
sqlalchemy.exc.InvalidRequestError: The unique() method must
    be invoked on this Result, as it contains results that
    include joined eager loads against collections
>>> log.setLevel(logging.WARNING)
>>> bookmarks = session.scalars(stmt).unique().all()
>>> len(bookmarks)
4
```

The rule of thumb: `selectinload` for collections (one-to-many and many-to-many), `joinedload` for single objects on the "one" side, such as `joinedload(Bookmark.owner)`, where the join adds columns but no rows. Options chain along paths, as in `selectinload(User.bookmarks).selectinload(Bookmark.tags)`, and the default strategy can be set on the relationship itself with `relationship(lazy="selectin")`.

To make the N+1 problem impossible to miss, forbid lazy loading. `raiseload("*")` as a query option, or `lazy="raise"` on a relationship, makes any unplanned load an error:

```python
>>> from sqlalchemy.orm import raiseload
>>> session.close()
>>> stmt = select(Bookmark).options(raiseload("*"))
>>> b = session.scalars(stmt).first()
>>> b.tags
sqlalchemy.exc.InvalidRequestError: 'Bookmark.tags' is not
    available due to lazy='raise'
```

> **Coming from JS/TS.** Prisma never loads relations implicitly: without `include`, `bookmark.tags` simply isn't there, which avoids N+1 by making you ask. TypeORM's lazy relations return a `Promise`, so a lazy load is at least visible as an `await`. SQLAlchemy's synchronous ORM hides the query behind an attribute access; `raiseload` gives you Prisma's explicitness, and the async API below gives you a hard error.

## Transactions and the unit of work

A session always works inside a transaction. It begins one implicitly on first use (the `BEGIN (implicit)` in the log) and ends it with `commit()` or `rollback()`. For a block of work that should commit on success and roll back on an exception, use `session.begin()` as a context manager, usually together with the session's own `with`, which closes it:

```python
>>> from sqlalchemy.exc import IntegrityError
>>> session.close()
>>> log.setLevel(logging.INFO)
>>> with Session(engine) as s, s.begin():
...     s.add(Tag(name="async"))
...
BEGIN (implicit)
INSERT INTO tags (name) VALUES (?)
[cached since 0.02622s ago] ('async',)
COMMIT
```

In an application you create sessions from a **`sessionmaker`**, a factory that holds the engine and the options, so the rest of the code only writes `with SessionLocal.begin() as s:`.

Between "add" and "commit" sits the **flush**: sending pending changes to the database inside the current transaction, without committing. The session flushes automatically before `commit()` and before every query (**autoflush**, so that a query sees your pending changes), and you can call `flush()` yourself when you need a generated key:

```python
>>> s = Session(engine)
>>> t = Tag(name="sql")
>>> s.add(t)
>>> print(t.id)
None
>>> s.flush()
BEGIN (implicit)
INSERT INTO tags (name) VALUES (?)
[cached since 0.02676s ago] ('sql',)
>>> t.id
6
>>> s.rollback()
ROLLBACK
>>> log.setLevel(logging.WARNING)
>>> s.scalars(select(Tag.name).order_by(Tag.id)).all()
['python', 'docs', 'db', 'web', 'async']
```

The flush wrote the row and got its ID, and the rollback took it away again; `sql` is not in the table. Flush is "make the database see it inside my transaction"; commit is "make it permanent and visible to everyone".

Constraint violations surface at flush time as `sqlalchemy.exc.IntegrityError`, which wraps the driver's exception in `.orig`. After a failed flush, the session's transaction is unusable until you roll back; any other call raises `PendingRollbackError`:

```python
>>> s.add(Tag(name="python"))
>>> try:
...     s.commit()
... except IntegrityError as e:
...     s.rollback()
...     print(type(e.orig).__name__, e.orig.sqlite_errorname)
...
IntegrityError SQLITE_CONSTRAINT_UNIQUE
```

The full message reads `(sqlite3.IntegrityError) UNIQUE constraint failed: tags.name`, followed by the SQL, the parameters and a link to SQLAlchemy's error page. In application code, catch `IntegrityError` around the commit and turn it into a domain error (a 409 Conflict, in the API below); don't check for duplicates with a `SELECT` first, because another request can insert the same row between your check and your insert. When you need a partial rollback inside a larger transaction, `with session.begin_nested():` opens a **savepoint**.

This is the **unit-of-work** pattern: you describe changes to objects, and the session works out the SQL, orders it by dependency and applies it atomically. Keep one session per unit of work, such as one request or one job, and never share one between threads or tasks.

## Async SQLAlchemy with PostgreSQL

FastAPI endpoints are `async def`, and a blocking database call in one would stall the event loop (Chapter 14). SQLAlchemy's asyncio extension provides async versions of the engine and session, on top of async drivers: **asyncpg** for PostgreSQL (`postgresql+asyncpg://`) and **aiosqlite** for SQLite (`sqlite+aiosqlite://`). The API mirrors the sync one, with `await` on everything that talks to the database:

| Sync | Async |
|---|---|
| `create_engine` | `create_async_engine` |
| `Session`, `sessionmaker` | `AsyncSession`, `async_sessionmaker` |
| `session.scalars(stmt)` | `await session.scalars(stmt)` |
| `session.commit()` | `await session.commit()` |
| `metadata.create_all(engine)` | `await conn.run_sync(metadata.create_all)` |

Internally, SQLAlchemy runs its synchronous ORM code inside a **greenlet** and suspends it whenever the driver has to wait. That only works when the call starts from an awaited method. An implicit load triggered by plain attribute access has nowhere to suspend, so it raises **`MissingGreenlet`**. The following script shows both ways to trigger it, and the fix. Run it against your own PostgreSQL database:

```python
import asyncio

from sqlalchemy import select
from sqlalchemy.exc import MissingGreenlet
from sqlalchemy.ext.asyncio import (
    AsyncSession, async_sessionmaker, create_async_engine,
)
from sqlalchemy.orm import selectinload

from orm import Base, Bookmark, Tag, User

URL = "postgresql+asyncpg://user:password@localhost:5432/app"
engine = create_async_engine(URL)
Session = async_sessionmaker(engine, expire_on_commit=False)


async def main() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async with Session.begin() as session:
        session.add(User(email="ann@example.com", bookmarks=[
            Bookmark(url="https://docs.python.org/3/",
                     title="Python docs",
                     tags=[Tag(name="python")]),
        ]))

    async with Session() as session:
        b = await session.scalar(select(Bookmark))
        print(b.title, b.created_at.tzinfo)
        try:
            print(b.tags)
        except MissingGreenlet as e:
            print("lazy load:", type(e).__name__)

    async with Session() as session:
        stmt = (select(Bookmark)
                .options(selectinload(Bookmark.tags)))
        b = await session.scalar(stmt)
        print([t.name for t in b.tags])

    async with AsyncSession(engine) as session:
        tag = Tag(name="async")
        session.add(tag)
        await session.commit()
        try:
            print(tag.name)
        except MissingGreenlet as e:
            print("expired:", type(e).__name__)

    await engine.dispose()


asyncio.run(main())
```

```text
Python docs UTC
lazy load: MissingGreenlet
['python']
expired: MissingGreenlet
```

The full message is `greenlet_spawn has not been called; can't call await_() here. Was IO attempted in an unexpected place?`, and the answer is always yes: some attribute access needed a query. The two causes are the two you saw:

- **A lazy relationship.** Load it eagerly with `selectinload` or `joinedload`, or, when you really want it on demand, add the `AsyncAttrs` mixin to `Base` and write `await b.awaitable_attrs.tags`.
- **An expired object after commit.** The last session was a plain `AsyncSession` with the default `expire_on_commit=True`, so reading `tag.name` after the commit needed a reload. Create sessions with **`expire_on_commit=False`**, as the `async_sessionmaker` above does; in a web request, the objects you return after a commit are the ones you just wrote, and reloading them would be wasted work anyway.

Two more details from the script. `engine.begin()` gives a Core connection inside a transaction, and `run_sync` calls a synchronous function such as `create_all` with it. `await engine.dispose()` closes the pool's connections before the event loop ends; skip it and asyncpg may warn about connections that were never closed. The `created_at` came back as an aware `datetime` in UTC, because the column is `timestamptz`.

A unique violation looks the same as on SQLite, with a different driver exception inside: `e.orig` is asyncpg's `UniqueViolationError` (SQLSTATE `23505`), and the message names the constraint, `duplicate key value violates unique constraint "uq_tags_name"`, thanks to the naming convention.

### SQLite for tests

Tests that touch the ORM can run against an in-memory SQLite database through aiosqlite: no server, a fresh schema per test, and milliseconds per test. With pytest-asyncio in auto mode (Chapter 15), the fixture is an async generator:

```python
from collections.abc import AsyncIterator

import pytest
from sqlalchemy.ext.asyncio import (
    AsyncSession, create_async_engine,
)

from app.orm import Base


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSession(engine,
                            expire_on_commit=False) as s:
        yield s
    await engine.dispose()
```

And tests that use it:

```python
import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.orm import Bookmark, User


async def test_url_unique_per_owner(
        session: AsyncSession) -> None:
    ann = User(email="a@x.test")
    session.add_all([
        Bookmark(url="https://a.test/", title="1",
                 owner=ann),
        Bookmark(url="https://a.test/", title="2",
                 owner=ann),
    ])
    with pytest.raises(IntegrityError):
        await session.commit()


async def test_unknown_owner(session: AsyncSession) -> None:
    session.add(Bookmark(url="https://a.test/", title="1",
                         owner_id=999))
    await session.commit()  # passes: SQLite ignores the FK
```

With `pythonpath = ["."]` (so that `app` is importable) and `asyncio_mode = "auto"` under `[tool.pytest]` in `pyproject.toml`, `uv run pytest -q` runs both:

```text
..                                                    [100%]
2 passed in 0.07s
```

The second test is a warning, not a recommendation. It passes because SQLite does not enforce foreign keys unless each connection runs `PRAGMA foreign_keys=ON`; the same insert on PostgreSQL fails with `ForeignKeyViolationError`. SQLite also differs in types, time zones, `RETURNING` support and locking. Use it for fast unit tests of your query logic, and run the suite against the real database as well; Chapter 19 sets up a PostgreSQL test database for the API.

## Migrations with Alembic

`create_all` creates missing tables but never changes existing ones. Once a database holds data, schema changes need **migrations**: versioned scripts that move the schema forward (and back) one step at a time. **Alembic**, by the author of SQLAlchemy, is the standard tool. Set it up in the project with the async template:

```bash
uv run alembic init -t async migrations
```

That creates `alembic.ini` (configuration and logging) and a `migrations/` folder with `env.py` (the script that connects and runs migrations), `script.py.mako` (the template for new migration files) and an empty `versions/`. A `pyproject_async` template puts the configuration in `pyproject.toml` instead of `alembic.ini`. Two edits to `env.py` connect it to your models and read the database URL from the environment instead of hard-coding it in `alembic.ini`:

```python
import os

from app.orm import Base

# ...
target_metadata = Base.metadata
config.set_main_option("sqlalchemy.url",
                       os.environ["DATABASE_URL"])
```

`target_metadata` is what **autogenerate** compares against the live database. Generate the first migration, review it, and apply it:

```bash
uv run alembic revision --autogenerate -m "create tables"
uv run alembic upgrade head
```

The generated file, trimmed to the `bookmarks` table (Alembic can run ruff on new files for you through `post_write_hooks` in `alembic.ini`; this one was formatted with a 60-character line length):

```python
"""create tables

Revision ID: ea4f46488cd2
Revises:
Create Date: 2026-12-17 21:33:54.806221

"""

# ... imports ...

# revision identifiers, used by Alembic.
revision: str = "ea4f46488cd2"
down_revision: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "bookmarks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column(
            "url", sa.String(length=2048), nullable=False
        ),
        # ... title, notes ...
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name=op.f("fk_bookmarks_owner_id"),
        ),
        sa.PrimaryKeyConstraint(
            "id", name=op.f("pk_bookmarks")
        ),
        sa.UniqueConstraint(
            "owner_id",
            "url",
            name=op.f("uq_bookmarks_owner_id_url"),
        ),
    )
    # ... users, tags, bookmark_tags ...


def downgrade() -> None:
    op.drop_table("bookmark_tags")
    op.drop_table("bookmarks")
    op.drop_table("users")
    op.drop_table("tags")
```

Each migration has a `revision` ID and a `down_revision`, the one it follows, so the files form a chain. `upgrade head` applies every migration the database hasn't seen, and records the current revision in a table called `alembic_version`. `alembic current` shows where a database is, `alembic history` lists the chain, `alembic downgrade -1` steps back one, and `alembic upgrade head --sql` prints the SQL instead of running it, for a DBA to review. `alembic check` exits with an error if the models have changes that no migration covers, which makes a useful CI step.

Now a second change: rename `notes` to `description` and add an `is_read` flag (importing `false` from `sqlalchemy`):

```python
    description: Mapped[str | None]
    is_read: Mapped[bool] = mapped_column(
        server_default=false())
```

Autogenerate reports what it found:

```text
Detected added column 'bookmarks.description'
Detected added column 'bookmarks.is_read'
Detected removed column 'bookmarks.notes'
```

The rename came out as add-and-drop, which would delete every note. Autogenerate compares two schemas; it can't know that the old and new columns are the same one. This is why you **review every generated migration**. The corrected `upgrade()`:

```python
def upgrade() -> None:
    op.alter_column(
        "bookmarks", "notes", new_column_name="description"
    )
    op.add_column(
        "bookmarks",
        sa.Column(
            "is_read",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
```

The `downgrade()` drops `is_read` and renames the column back. Upgrading and then running `alembic downgrade -1` on a database with a note in it kept the note both ways. The `server_default` matters too: adding a `NOT NULL` column to a table with rows fails unless the database can fill in a value for the existing rows.

What autogenerate does not detect, or gets wrong:

- **Renames** of tables and columns: they appear as a drop plus an add.
- **Changes to server defaults**, unless you pass `compare_server_default=True` to `context.configure` in `env.py` (type changes are compared by default).
- **Constraints without names**, which it cannot drop or alter reliably; hence the naming convention.
- Some type details, such as the values of a non-native `Enum` and changes to `CHECK` constraints.
- **Data migrations**: filling a new column from old ones, splitting a table. Write those by hand with `op.execute()` in the same migration.

Two more habits: run migrations as a separate step of a deployment (Chapter 20), not from the application's startup code, and commit migration files with the model change they belong to. Values with a `%` in the URL, such as an encoded password, must be doubled (`%%`) when passed to `set_main_option`, because the configuration uses `configparser` interpolation.

> **Coming from JS/TS.** `alembic revision --autogenerate` is `prisma migrate dev --create-only` or `drizzle-kit generate`: diff the schema in code against the database and write a migration. `alembic upgrade head` is `prisma migrate deploy` or `drizzle-kit migrate`. The difference is the format: Prisma and Drizzle generate SQL files, Alembic generates Python with `op.*` calls, which are easier to edit and can contain logic. Prisma's migrations are forward-only by default; Alembic writes a `downgrade()` for every step. Renames are hard for all of them: drizzle-kit asks interactively whether a column was renamed, Prisma generates drop-and-add with a data-loss warning, and Alembic silently writes drop-and-add.

## Using it from FastAPI

The API needs one session per request: created when a request arrives, closed when the response has been sent, and never shared. FastAPI does this with a **dependency**, a function that it calls for each request and whose result it passes to the endpoint. Chapter 18 covers `Depends` properly; here is the minimum, in `app/database.py`:

```python
import os
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import (
    AsyncSession, async_sessionmaker, create_async_engine,
)

engine = create_async_engine(os.environ["DATABASE_URL"])
SessionLocal = async_sessionmaker(engine,
                                  expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]
```

The engine is created once per process, at import; the session is created per request. `get_session` is a generator: FastAPI runs it up to `yield`, passes the session to the endpoint, and resumes it when the request is done, so the `async with` closes the session (rolling back anything uncommitted) whatever happened. An endpoint just declares a parameter of type `SessionDep`.

The router from Chapter 16 changes in three ways: the endpoints become `async def`, the dict is replaced by queries, and `BookmarkOut` must turn `Tag` objects into names. Delete the `Bookmark` dataclass from `app/models.py` (the ORM class replaces it) and give `BookmarkOut.tags` a before-validator (with `BeforeValidator` added to the `pydantic` import):

```python
def tag_names(tags: list[object]) -> list[object]:
    return [getattr(t, "name", t) for t in tags]


class BookmarkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    url: HttpUrl
    title: str
    tags: Annotated[list[str], BeforeValidator(tag_names)]
    created_at: datetime
    # ... domain as before ...
```

Two endpoints of `app/routers/bookmarks.py` show the pattern; the others follow the same shape:

```python
from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import SessionDep
from app.models import BookmarkCreate, BookmarkOut
from app.orm import Bookmark, Tag

router = APIRouter(prefix="/bookmarks", tags=["bookmarks"])
OWNER_ID = 1  # the logged-in user, from Chapter 18


async def get_tags(session: AsyncSession,
                   names: list[str]) -> list[Tag]:
    if not names:
        return []
    stmt = select(Tag).where(Tag.name.in_(names))
    found = {t.name: t for t in await session.scalars(stmt)}
    return [found.get(n) or Tag(name=n) for n in names]


@router.post("", response_model=BookmarkOut,
             status_code=status.HTTP_201_CREATED)
async def create_bookmark(data: BookmarkCreate,
                          session: SessionDep) -> Bookmark:
    bookmark = Bookmark(
        url=str(data.url), title=data.title,
        owner_id=OWNER_ID,
        tags=await get_tags(session, data.tags),
    )
    session.add(bookmark)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "Bookmark exists") from None
    return bookmark


@router.get("/{bookmark_id}", response_model=BookmarkOut)
async def get_bookmark(bookmark_id: int,
                       session: SessionDep) -> Bookmark:
    bookmark = await session.get(
        Bookmark, bookmark_id,
        options=[selectinload(Bookmark.tags)])
    if bookmark is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND,
                            "Bookmark not found")
    return bookmark
```

Every rule from this chapter shows up here. `get_tags` reuses existing tags and creates the missing ones, so the unique constraint on `tags.name` holds (under concurrent writes creating the same brand-new tag, a second request can hit `IntegrityError` on `uq_tags_name`; in production, use PostgreSQL `INSERT ... ON CONFLICT DO NOTHING` or inspect the constraint name before returning 409). The commit's `IntegrityError` becomes a 409 after rolling back, rather than a `SELECT` before the insert. `get` loads the tags eagerly with `selectinload`, because serialising `bookmark.tags` lazily would raise `MissingGreenlet`. After the commit in `create_bookmark`, nothing is expired, so the response can be built from the object: `created_at` came back from the database with the `INSERT ... RETURNING`, and the tags are the objects in memory. With `DATABASE_URL` set and the migrations applied, `uvicorn app.main:app` serves it:

```bash
curl -X POST localhost:8000/bookmarks \
  -H "content-type: application/json" \
  -d '{"url": "https://docs.python.org/3/",
       "title": "Python docs", "tags": ["Python", "docs"]}'
```

```json
{"id": 2, "url": "https://docs.python.org/3/",
 "title": "Python docs", "tags": ["docs", "python"],
 "created_at": "2026-12-17T19:35:56.495813Z",
 "domain": "docs.python.org"}
```

(The JSON is reformatted to fit the page.) The same request again returns `409` with `{"detail":"Bookmark exists"}`, and `GET /bookmarks/99` returns `404`. The ID is 2 because a row was already in the table; the failed insert also used up ID 3, since PostgreSQL sequences don't roll back, which is one more reason never to expect IDs without gaps.

## Sharp edges

- **f-strings in SQL**: SQL injection. Always pass values as parameters, in raw drivers and in `text()` queries alike.
- **`with con:` in `sqlite3`** commits or rolls back but leaves the connection open.
- **N+1 queries** hide behind attribute access. Read the SQL log in development, and use `selectinload`, `joinedload` or `raiseload`.
- **`joinedload` on a collection** needs `.unique()` on the result.
- **Lazy loads and expired attributes in async code** raise `MissingGreenlet`. Load eagerly and use `expire_on_commit=False`.
- **A session after a failed flush** must be rolled back before it can be used again.
- **Sharing a session** between requests, threads or tasks. One session per unit of work.
- **Trusting autogenerate**: renames become drop-and-add, and data is lost. Review every migration.
- **SQLite in tests** ignores foreign keys by default and differs from PostgreSQL in types and time zones.
- **Naive timestamps**: use `DateTime(timezone=True)` and aware datetimes.

## Mental model checklist

- A DB-API connection runs statements with parameters and owns the transaction; `with con:` is a transaction, not a close.
- An Engine is a dialect plus a connection pool, created once per process.
- A model class becomes a `Table` in `Base.metadata` through `__init_subclass__`; `Mapped[T]` gives the type and nullability.
- A Session is a unit of work with an identity map: it tracks new, dirty and deleted objects and flushes them in dependency order.
- Flush sends SQL inside the transaction; commit makes it permanent and expires loaded objects.
- `select()` builds statements; `scalars()` returns objects, `execute()` returns rows.
- Relationships load lazily unless the query or the mapping says otherwise.
- Async SQLAlchemy runs the ORM in a greenlet; any implicit IO outside an `await` raises `MissingGreenlet`.
- Alembic migrations form a chain of revisions; autogenerate drafts them from a schema diff, and you review them.

## Key takeaways

- Use parameters for every value in SQL; formatting values into queries is never safe.
- Use SQLAlchemy 2.0-style code: `DeclarativeBase`, `Mapped[...]`, `mapped_column`, `select()`, `session.scalars()`.
- Give `Base.metadata` a naming convention from the start, and store timestamps with time zones.
- Decide how each query loads its relationships; `selectinload` is the safe default for collections.
- Keep one session per request or job, created from a `sessionmaker`, and let `session.begin()` or the request dependency commit or roll back.
- Catch `IntegrityError` at commit time instead of checking for duplicates first.
- In async code, use `create_async_engine`, `async_sessionmaker(expire_on_commit=False)` and eager loading.
- Test query logic on SQLite for speed, but also against the real database.
- Manage the schema with Alembic, review every autogenerated migration, and run migrations as a deployment step.

## Review Questions

1. What does PEP 249 define, and which three objects does a DB-API program work with?
2. What does `sqlite3.paramstyle` return, and what placeholders do psycopg and asyncpg use?
3. Find the bug:

    ```python
    def find(con, email):
        sql = f"select * from users where email = '{email}'"
        return con.execute(sql).fetchone()
    ```

4. What does `with sqlite3.connect("app.db") as con:` do at the end of the block when the block succeeds? When it raises? Is the connection closed?
5. What is the difference between SQLAlchemy Core and the ORM?
6. In a model, what column does `notes: Mapped[str | None]` produce, with no `mapped_column()` call?
7. Which Python mechanism does `DeclarativeBase` use to turn a class into a mapped table, and what does its metaclass do?
8. Why does `bookmarks: Mapped[list[Bookmark]]` in `User` work without quotes on Python 3.15 but fail on 3.13?
9. What does `back_populates` do? What does `secondary=` do?
10. Why should `Base.metadata` have a naming convention?
11. What does this print?

    ```python
    b = Bookmark(url="https://a.test/", title="A")
    print(b.id, b.tags)
    ```

12. What is the difference between `session.scalars(stmt)` and `session.execute(stmt)` for `select(Bookmark)`? For `select(Bookmark.id, Bookmark.title)`?
13. What do `one()`, `one_or_none()`, `first()` and `scalar()` return when the query finds no rows? When it finds two?
14. Write a query for the titles of bookmarks tagged `python`, ordered by title.
15. Why does `session.get(Bookmark, 3)` sometimes run no SQL at all?
16. You added two users with three bookmarks each by calling `session.add()` on the users only. Why are the bookmarks saved too?
17. What does `session.commit()` do to the objects in the session, and why? Which option turns it off?
18. Explain the N+1 problem with the SQL that this loop produces for 100 bookmarks:

    ```python
    for b in session.scalars(select(Bookmark)):
        print(b.owner.email)
    ```

19. When would you choose `selectinload` and when `joinedload`? Why does `joinedload(Bookmark.tags)` need `.unique()`?
20. What is the difference between `flush()` and `commit()`? When does the session flush on its own?
21. Find the bug:

    ```python
    def add_tag(session, name):
        stmt = select(Tag).where(Tag.name == name)
        if session.scalar(stmt):
            raise ValueError("exists")
        session.add(Tag(name=name))
        session.commit()
    ```

22. After a commit raised `IntegrityError`, the next query on the same session raises an error. Which one, and what must you do?
23. What does `MissingGreenlet` mean? Name its two common causes and the fix for each.
24. Why does async code need `await conn.run_sync(Base.metadata.create_all)` instead of calling `create_all` directly?
25. Give two ways in which an in-memory SQLite test database can pass tests that would fail on PostgreSQL.
26. What do `alembic revision --autogenerate`, `alembic upgrade head` and `alembic downgrade -1` do? Where does Alembic record the current revision?
27. You renamed a column in a model and ran autogenerate. What does the migration contain, and how do you fix it?
28. Why does adding a `NOT NULL` column to a table with rows need a `server_default` (or a data migration)?
29. Why does `get_session` in the FastAPI example use `yield` instead of `return`?
30. Design: the bookmarks list endpoint returns 50 bookmarks with their tags and owners. Which loading options would you use, and how many queries should it run?
