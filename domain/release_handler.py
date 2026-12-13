"""舱位开放。业务写入与关联状态变更共享一个事务。"""
import re
from domain.pods import PodsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'pods'
COMMAND = 'release'
TITLE = '舱位开放'
INPUTS = {
    'pod': 'str',
    'floor_no': 'int',
    'seats': 'int',
    'windows': 'list',
    'enabled': 'bool',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    pod = check('pod', body['pod'], str)
    floor_no = check('floor_no', body['floor_no'], int)
    seats = check('seats', body['seats'], int)
    windows = check('windows', body['windows'], list)
    enabled = check('enabled', body['enabled'], bool)
    rows = _u.rows
    old = _u.one(TABLE, pod)
    require(1 <= seats <= 20 and floor_no > 0, 'bad_pod')
    intervals = []
    for w in windows:
        require(re.fullmatch('[0-9]{1,4}-[0-9]{1,4}', w), 'bad_window')
        a, b = map(int, w.split('-'))
        require(a < b <= 1440, 'wrong_day')
        intervals.append((a, b))
    merged = []
    for a, b in sorted(intervals):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(b, merged[-1][1])
        else:
            merged.append([a, b])
    require(merged, 'no_window')
    windows = [f'{a}-{b}' for a, b in merged]
    require(not old or not any((t['pod'] == pod and t['status'] == 'held' for t in rows('tickets'))), 'has_hold')
    require(not old or old['floor_no'] == floor_no, 'pod_moved')
    return _u.save(TABLE, {
        'pod': pod,
        'floor_no': floor_no,
        'seats': seats,
        'windows': windows,
        'enabled': enabled,
    })
