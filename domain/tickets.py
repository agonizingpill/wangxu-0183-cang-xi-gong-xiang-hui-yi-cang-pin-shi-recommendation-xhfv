"""占用凭单的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class TicketsRecord:
    ticket: str
    suggestion: str
    pod: str
    meeting: str
    begins: int
    ends: int
    status: str
    rev: int

    identity = 'ticket'
    schema = """
CREATE TABLE IF NOT EXISTS "tickets" (
    "ticket" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("ticket")) > 0),
    "suggestion" TEXT NOT NULL CHECK(length(trim("suggestion")) > 0),
    "pod" TEXT NOT NULL CHECK(length(trim("pod")) > 0),
    "meeting" TEXT NOT NULL CHECK(length(trim("meeting")) > 0),
    "begins" INTEGER NOT NULL,
    "ends" INTEGER NOT NULL,
    "status" TEXT NOT NULL CHECK(length(trim("status")) > 0),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "tickets_suggestion" ON "tickets"("suggestion", "ticket");
CREATE INDEX IF NOT EXISTS "tickets_pod" ON "tickets"("pod", "ticket");
"""

    def __post_init__(self):
        self.ticket = check('ticket', self.ticket, str)
        self.suggestion = check('suggestion', self.suggestion, str)
        self.pod = check('pod', self.pod, str)
        self.meeting = check('meeting', self.meeting, str)
        self.begins = check('begins', self.begins, int)
        self.ends = check('ends', self.ends, int)
        self.status = check('status', self.status, str)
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
            self.suggestion,
            self.pod,
            self.meeting,
            self.begins,
            self.ends,
            self.status,
            self.rev,
        )
        db.execute('''
            INSERT INTO "tickets" ("ticket", "suggestion", "pod", "meeting", "begins", "ends", "status", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("ticket") DO UPDATE SET
                "suggestion" = excluded."suggestion",
                "pod" = excluded."pod",
                "meeting" = excluded."meeting",
                "begins" = excluded."begins",
                "ends" = excluded."ends",
                "status" = excluded."status",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            ticket=row['ticket'],
            suggestion=row['suggestion'],
            pod=row['pod'],
            meeting=row['meeting'],
            begins=row['begins'],
            ends=row['ends'],
            status=row['status'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "tickets" WHERE "ticket" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "tickets" ORDER BY "ticket"')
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
        source = ' FROM "tickets" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "ticket" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
