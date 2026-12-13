"""舱位开放的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class PodsRecord:
    pod: str
    floor_no: int
    seats: int
    windows: list
    enabled: bool
    rev: int

    identity = 'pod'
    schema = """
CREATE TABLE IF NOT EXISTS "pods" (
    "pod" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("pod")) > 0),
    "floor_no" INTEGER NOT NULL,
    "seats" INTEGER NOT NULL,
    "windows" TEXT NOT NULL CHECK(json_valid("windows") AND json_type("windows") = 'array'),
    "enabled" INTEGER NOT NULL CHECK("enabled" IN (0, 1)),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);

"""

    def __post_init__(self):
        self.pod = check('pod', self.pod, str)
        self.floor_no = check('floor_no', self.floor_no, int)
        self.seats = check('seats', self.seats, int)
        self.windows = check('windows', self.windows, list)
        self.enabled = check('enabled', self.enabled, bool)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.pod, 'different_record')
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
            self.pod,
            self.floor_no,
            self.seats,
            encode(self.windows),
            self.enabled,
            self.rev,
        )
        db.execute('''
            INSERT INTO "pods" ("pod", "floor_no", "seats", "windows", "enabled", "rev")
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT("pod") DO UPDATE SET
                "floor_no" = excluded."floor_no",
                "seats" = excluded."seats",
                "windows" = excluded."windows",
                "enabled" = excluded."enabled",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            pod=row['pod'],
            floor_no=row['floor_no'],
            seats=row['seats'],
            windows=decode(row['windows']),
            enabled=bool(row['enabled']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "pods" WHERE "pod" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "pods" ORDER BY "pod"')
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
        source = ' FROM "pods" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "pod" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
