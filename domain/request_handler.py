"""会议需求。业务写入与关联状态变更共享一个事务。"""

from domain.meetings import MeetingsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'meetings'
COMMAND = 'request'
TITLE = '会议需求'
INPUTS = {
    'meeting': 'str',
    'headcount': 'int',
    'earliest': 'int',
    'latest': 'int',
    'duration': 'int',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    meeting = check('meeting', body['meeting'], str)
    headcount = check('headcount', body['headcount'], int)
    earliest = check('earliest', body['earliest'], int)
    latest = check('latest', body['latest'], int)
    duration = check('duration', body['duration'], int)
    rows = _u.rows

    require(0 <= earliest < latest <= 1440, 'bad_range')
    require(10 <= duration <= latest - earliest, 'duration_outside')
    require(headcount > 0, 'bad_party')
    require(not any((t['meeting'] == meeting for t in rows('tickets'))), 'already_booked')
    return _u.save(TABLE, {
        'meeting': meeting,
        'headcount': headcount,
        'earliest': earliest,
        'latest': latest,
        'duration': duration,
    })
