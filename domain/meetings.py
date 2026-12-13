"""会议需求的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class MeetingsRecord:
    meeting: str
    headcount: int
    earliest: int
    latest: int
    duration: int
    rev: int

    identity = 'meeting'
    schema = """
CREATE TABLE IF NOT EXISTS "meetings" (
    "meeting" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("meeting")) > 0),
    "headcount" INTEGER NOT NULL,
    "earliest" INTEGER NOT NULL,
    "latest" INTEGER NOT NULL,
    "duration" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);

"""

    def __post_init__(self):
        self.meeting = check('meeting', self.meeting, str)
        self.headcount = check('headcount', self.headcount, int)
        self.earliest = check('earliest', self.earliest, int)
        self.latest = check('latest', self.latest, int)
        self.duration = check('duration', self.duration, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.meeting, 'different_record')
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
            self.meeting,
            self.headcount,
            self.earliest,
            self.latest,
            self.duration,
            self.rev,
        )
        db.execute('''
            INSERT INTO "meetings" ("meeting", "headcount", "earliest", "latest", "duration", "rev")
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT("meeting") DO UPDATE SET
                "headcount" = excluded."headcount",
                "earliest" = excluded."earliest",
                "latest" = excluded."latest",
                "duration" = excluded."duration",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            meeting=row['meeting'],
            headcount=row['headcount'],
            earliest=row['earliest'],
            latest=row['latest'],
            duration=row['duration'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "meetings" WHERE "meeting" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "meetings" ORDER BY "meeting"')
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
        source = ' FROM "meetings" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "meeting" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
