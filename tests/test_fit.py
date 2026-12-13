from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_fit_outcome(self):
        self.before(3)
        result = run(self.path, 'fit', {'suggestion': 'q', 'meeting': 'm'})
        for column, expected in {'picks': ['A', 'B']}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'suggestions', 'q'))

    def test_suggestions_filter(self):
        self.before(4)
        items = query(self.path, 'suggestions', criteria={'suggestion': 'q'})
        self.assertEqual(1, items['total'])
        self.assertEqual('q', items['items'][0]['suggestion'])

    def test_fit_idempotent_retry(self):
        self.before(3)
        body = {'suggestion': 'q', 'meeting': 'm'}
        result = run(self.path, 'fit', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'fit', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_fit_stale_write(self):
        self.before(4)
        self.denied('fit', {'suggestion': 'q', 'meeting': 'm'}, 'outdated', expected=0)

    def test_suggestions_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'suggestions', 'q')
        versions = query(self.path, 'suggestions', 'q', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_suggestion(self):
        self.before(3)
        body = {'suggestion': 'q', 'meeting': 'm'}
        del body['suggestion']
        self.denied('fit', body, 'missing')

    def test_missing_meeting_after_2(self):
        self.before(2)
        self.denied('fit', {'suggestion': 'z', 'meeting': 'm'}, 'missing_meeting')

    def test_meeting_fulfilled_after_5(self):
        self.before(5)
        self.denied('fit', {'suggestion': 's', 'meeting': 'm'}, 'meeting_fulfilled')
