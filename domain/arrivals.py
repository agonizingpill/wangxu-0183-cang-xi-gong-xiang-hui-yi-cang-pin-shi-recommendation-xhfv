"""到场核销的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class ArrivalsRecord:
    ticket: str
    minute: int
    arrived: bool
    outcome: str
    rev: int

    identity = 'ticket'
    schema = """
CREATE TABLE IF NOT EXISTS "arrivals" (
    "ticket" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("ticket")) > 0),
    "minute" INTEGER NOT NULL,
    "arrived" INTEGER NOT NULL CHECK("arrived" IN (0, 1)),
    "outcome" TEXT NOT NULL CHECK(length(trim("outcome")) > 0),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);

"""

    def __post_init__(self):
        self.ticket = check('ticket', self.ticket, str)
        self.minute = check('minute', self.minute, int)
        self.arrived = check('arrived', self.arrived, bool)
        self.outcome = check('outcome', self.outcome, str)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.ticket, 'different_record')
            require(previous['rev'] + 1 == self.rev, 'revision_gap')
        else:
            require(self.rev == 1, 'no_predecessor')
        before = previous or {}
        changes = {}
        for field, value in self.as_record().items():
            if field in ('rev', self.identity):
                continue
            if field not in before or before[field] != value:
                changes[field] = {'from': before.get(field), 'to': value}
        return changes

    def write(self, db):
        parameters = (
            self.ticket,
            self.minute,
            self.arrived,
            self.outcome,
            self.rev,
        )
        db.execute('''
            INSERT INTO "arrivals" ("ticket", "minute", "arrived", "outcome", "rev")
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT("ticket") DO UPDATE SET
                "minute" = excluded."minute",
                "arrived" = excluded."arrived",
                "outcome" = excluded."outcome",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            ticket=row['ticket'],
            minute=row['minute'],
            arrived=bool(row['arrived']),
            outcome=row['outcome'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "arrivals" WHERE "ticket" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "arrivals" ORDER BY "ticket"')
        return [cls.unpack(item) for item in cursor]

    @classmethod
    def select(cls, db, criteria, limit, offset):
        kinds = {column.name: column.type for column in fields(cls)}
        clauses = []
        parameters = []
        require(type(criteria) is dict, 'invalid_filter')
        for name, raw in criteria.items():
            require(name in kinds, 'unknown_filter', name)
            kind = kinds[name]
            value = check(name, raw, kind)
            if kind in (dict, list):
                value = encode(value)
            clauses.append(f'"{name}" = ?')
            parameters.append(value)
        condition = ' AND '.join(clauses) or '1'
        source = ' FROM "arrivals" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "ticket" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
