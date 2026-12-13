from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_release_outcome(self):
        self.before(0)
        result = run(self.path, 'release', {'pod': 'A', 'floor_no': 3, 'seats': 4, 'windows': ['540-570', '570-600'], 'enabled': True})
        for column, expected in {'windows': ['540-600']}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'pods', 'A'))

    def test_pods_filter(self):
        self.before(1)
        items = query(self.path, 'pods', criteria={'pod': 'A'})
        self.assertEqual(1, items['total'])
        self.assertEqual('A', items['items'][0]['pod'])

    def test_release_idempotent_retry(self):
        self.before(0)
        body = {'pod': 'A', 'floor_no': 3, 'seats': 4, 'windows': ['540-570', '570-600'], 'enabled': True}
        result = run(self.path, 'release', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'release', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_release_stale_write(self):
        self.before(1)
        self.denied('release', {'pod': 'A', 'floor_no': 3, 'seats': 4, 'windows': ['540-570', '570-600'], 'enabled': True}, 'outdated', expected=0)

    def test_pods_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'pods', 'A')
        versions = query(self.path, 'pods', 'A', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_pod(self):
        self.before(0)
        body = {'pod': 'A', 'floor_no': 3, 'seats': 4, 'windows': ['540-570', '570-600'], 'enabled': True}
        del body['pod']
        self.denied('release', body, 'missing')

    def test_has_hold_after_5(self):
        self.before(5)
        self.denied('release', {'pod': 'A', 'floor_no': 3, 'seats': 4, 'windows': ['540-560'], 'enabled': False}, 'has_hold')
