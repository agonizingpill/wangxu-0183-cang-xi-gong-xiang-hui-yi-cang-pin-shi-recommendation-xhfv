"""拼时空档匹配。业务写入与关联状态变更共享一个事务。"""

from domain.suggestions import SuggestionsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'suggestions'
COMMAND = 'fit'
TITLE = '拼时空档匹配'
INPUTS = {
    'suggestion': 'str',
    'meeting': 'str',
}
OUTPUTS = ['picks', 'starts', 'attendance_pct', 'pod_revs', 'meeting_rev']


def apply(_u, body):
    shape(body, INPUTS)
    suggestion = check('suggestion', body['suggestion'], str)
    meeting = check('meeting', body['meeting'], str)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, suggestion)
    j = one('meetings', meeting)
    require(j, 'missing_meeting')
    require(not any((t['meeting'] == meeting for t in rows('tickets'))), 'meeting_fulfilled')
    require(not old, 'snapshot_frozen')
    meeting_rev = j['rev']
    starts, attendance_pct, pod_revs, costs = ({}, {}, {}, {})
    for p in rows('pods'):
        if not p['enabled'] or p['seats'] < j['headcount']:
            continue
        code = p['pod']
        gaps = [tuple(map(int, w.split('-'))) for w in p['windows']]
        past = []
        for t in rows('tickets'):
            if t['pod'] != code:
                continue
            if t['status'] != 'held':
                past.append(t['status'] == 'attended')
            parts = []
            for a, b in gaps:
                parts.extend([(a, min(b, t['begins'])), (max(a, t['ends']), b)])
            gaps = [(a, b) for a, b in parts if a < b]
        options = [(b - a - j['duration'], max(a, j['earliest'])) for a, b in gaps if min(b, j['latest']) - max(a, j['earliest']) >= j['duration']]
        if options:
            slack, starts[code] = min(options)
            pod_revs[code] = p['rev']
            attendance_pct[code] = round(100 * (sum(past) + 1) / (len(past) + 2), 2)
            costs[code] = (-attendance_pct[code], slack, starts[code], code)
    picks = sorted(costs, key=costs.get)
    return _u.save(TABLE, {
        'suggestion': suggestion,
        'meeting': meeting,
        'picks': picks,
        'starts': starts,
        'attendance_pct': attendance_pct,
        'pod_revs': pod_revs,
        'meeting_rev': meeting_rev,
    })
