"""拼时空档匹配的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class SuggestionsRecord:
    suggestion: str
    meeting: str
    picks: list
    starts: dict
    attendance_pct: dict
    pod_revs: dict
    meeting_rev: int
    rev: int

    identity = 'suggestion'
    schema = """
CREATE TABLE IF NOT EXISTS "suggestions" (
    "suggestion" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("suggestion")) > 0),
    "meeting" TEXT NOT NULL CHECK(length(trim("meeting")) > 0),
    "picks" TEXT NOT NULL CHECK(json_valid("picks") AND json_type("picks") = 'array'),
    "starts" TEXT NOT NULL CHECK(json_valid("starts") AND json_type("starts") = 'object'),
    "attendance_pct" TEXT NOT NULL CHECK(json_valid("attendance_pct") AND json_type("attendance_pct") = 'object'),
    "pod_revs" TEXT NOT NULL CHECK(json_valid("pod_revs") AND json_type("pod_revs") = 'object'),
    "meeting_rev" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "suggestions_meeting" ON "suggestions"("meeting", "suggestion");
"""

    def __post_init__(self):
        self.suggestion = check('suggestion', self.suggestion, str)
        self.meeting = check('meeting', self.meeting, str)
        self.picks = check('picks', self.picks, list)
        self.starts = check('starts', self.starts, dict)
        self.attendance_pct = check('attendance_pct', self.attendance_pct, dict)
        self.pod_revs = check('pod_revs', self.pod_revs, dict)
        self.meeting_rev = check('meeting_rev', self.meeting_rev, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.suggestion, 'different_record')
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
            self.suggestion,
            self.meeting,
            encode(self.picks),
            encode(self.starts),
            encode(self.attendance_pct),
            encode(self.pod_revs),
            self.meeting_rev,
            self.rev,
        )
        db.execute('''
            INSERT INTO "suggestions" ("suggestion", "meeting", "picks", "starts", "attendance_pct", "pod_revs", "meeting_rev", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("suggestion") DO UPDATE SET
                "meeting" = excluded."meeting",
                "picks" = excluded."picks",
                "starts" = excluded."starts",
                "attendance_pct" = excluded."attendance_pct",
                "pod_revs" = excluded."pod_revs",
                "meeting_rev" = excluded."meeting_rev",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            suggestion=row['suggestion'],
            meeting=row['meeting'],
            picks=decode(row['picks']),
            starts=decode(row['starts']),
            attendance_pct=decode(row['attendance_pct']),
            pod_revs=decode(row['pod_revs']),
            meeting_rev=row['meeting_rev'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "suggestions" WHERE "suggestion" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "suggestions" ORDER BY "suggestion"')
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
        source = ' FROM "suggestions" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "suggestion" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
