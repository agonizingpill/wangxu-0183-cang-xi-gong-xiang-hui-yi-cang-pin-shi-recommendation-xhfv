from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_hold_outcome(self):
        self.before(4)
        result = run(self.path, 'hold', {'ticket': 't', 'suggestion': 'q', 'pod': 'A'})
        for column, expected in {'begins': 540, 'ends': 590}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'tickets', 't'))

    def test_tickets_filter(self):
        self.before(5)
        items = query(self.path, 'tickets', criteria={'ticket': 't'})
        self.assertEqual(1, items['total'])
        self.assertEqual('t', items['items'][0]['ticket'])

    def test_hold_idempotent_retry(self):
        self.before(4)
        body = {'ticket': 't', 'suggestion': 'q', 'pod': 'A'}
        result = run(self.path, 'hold', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'hold', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_hold_stale_write(self):
        self.before(5)
        self.denied('hold', {'ticket': 't', 'suggestion': 'q', 'pod': 'A'}, 'outdated', expected=0)

    def test_tickets_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'tickets', 't')
        versions = query(self.path, 'tickets', 't', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_ticket(self):
        self.before(4)
        body = {'ticket': 't', 'suggestion': 'q', 'pod': 'A'}
        del body['ticket']
        self.denied('hold', body, 'missing')

    def test_no_offer_after_4(self):
        self.before(4)
        self.denied('hold', {'ticket': 'T', 'suggestion': 'q', 'pod': 'C'}, 'no_offer')

    def test_duplicate_booking_after_5(self):
        self.before(5)
        self.denied('hold', {'ticket': 'u', 'suggestion': 'q', 'pod': 'B'}, 'duplicate_booking')
