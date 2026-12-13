"""占用凭单。业务写入与关联状态变更共享一个事务。"""

from domain.tickets import TicketsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'tickets'
COMMAND = 'hold'
TITLE = '占用凭单'
INPUTS = {
    'ticket': 'str',
    'suggestion': 'str',
    'pod': 'str',
}
OUTPUTS = ['meeting', 'begins', 'ends', 'status']


def apply(_u, body):
    shape(body, INPUTS)
    ticket = check('ticket', body['ticket'], str)
    suggestion = check('suggestion', body['suggestion'], str)
    pod = check('pod', body['pod'], str)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, ticket)
    s = one('suggestions', suggestion)
    require(s and pod in s['picks'], 'no_offer')
    meeting = s['meeting']
    j = one('meetings', meeting)
    require(j['rev'] == s['meeting_rev'] and one('pods', pod)['rev'] == s['pod_revs'][pod], 'refresh')
    begins = s['starts'][pod]
    ends = begins + j['duration']
    require(not old, 'ticket_reused')
    for t in rows('tickets'):
        require(t['meeting'] != meeting, 'duplicate_booking')
        require(t['pod'] != pod or begins >= t['ends'] or ends <= t['begins'], 'occupied')
    status = 'held'
    return _u.save(TABLE, {
        'ticket': ticket,
        'suggestion': suggestion,
        'pod': pod,
        'meeting': meeting,
        'begins': begins,
        'ends': ends,
        'status': status,
    })
