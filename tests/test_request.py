from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_request_outcome(self):
        self.before(2)
        result = run(self.path, 'request', {'meeting': 'm', 'headcount': 3, 'earliest': 540, 'latest': 600, 'duration': 50})
        for column, expected in {'duration': 50}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'meetings', 'm'))

    def test_meetings_filter(self):
        self.before(3)
        items = query(self.path, 'meetings', criteria={'meeting': 'm'})
        self.assertEqual(1, items['total'])
        self.assertEqual('m', items['items'][0]['meeting'])

    def test_request_idempotent_retry(self):
        self.before(2)
        body = {'meeting': 'm', 'headcount': 3, 'earliest': 540, 'latest': 600, 'duration': 50}
        result = run(self.path, 'request', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'request', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_request_stale_write(self):
        self.before(3)
        self.denied('request', {'meeting': 'm', 'headcount': 3, 'earliest': 540, 'latest': 600, 'duration': 50}, 'outdated', expected=0)

    def test_meetings_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'meetings', 'm')
        versions = query(self.path, 'meetings', 'm', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_meeting(self):
        self.before(2)
        body = {'meeting': 'm', 'headcount': 3, 'earliest': 540, 'latest': 600, 'duration': 50}
        del body['meeting']
        self.denied('request', body, 'missing')

    def test_already_booked_after_5(self):
        self.before(5)
        self.denied('request', {'meeting': 'm', 'headcount': 4, 'earliest': 550, 'latest': 610, 'duration': 30}, 'already_booked')
