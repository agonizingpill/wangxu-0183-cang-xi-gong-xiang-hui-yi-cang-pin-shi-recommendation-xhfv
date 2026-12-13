"""到场核销。业务写入与关联状态变更共享一个事务。"""

from domain.arrivals import ArrivalsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'arrivals'
COMMAND = 'settle'
TITLE = '到场核销'
INPUTS = {
    'ticket': 'str',
    'minute': 'int',
    'arrived': 'bool',
}
OUTPUTS = ['outcome']


def apply(_u, body):
    shape(body, INPUTS)
    ticket = check('ticket', body['ticket'], str)
    minute = check('minute', body['minute'], int)
    arrived = check('arrived', body['arrived'], bool)
    one = _u.one
    save = _u.save

    t = one('tickets', ticket)
    require(t and t['status'] == 'held', 'already_settled')
    if arrived:
        require(t['begins'] <= minute < t['ends'], 'out_of_slot')
    else:
        require(minute >= t['ends'], 'too_early')
    outcome = 'attended' if arrived else 'missed'
    t['status'] = outcome
    save('tickets', t)
    return _u.save(TABLE, {
        'ticket': ticket,
        'minute': minute,
        'arrived': arrived,
        'outcome': outcome,
    })
