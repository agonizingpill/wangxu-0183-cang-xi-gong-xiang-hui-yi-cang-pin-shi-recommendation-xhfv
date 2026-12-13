from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_settle_outcome(self):
        self.before(7)
        result = run(self.path, 'settle', {'ticket': 't', 'minute': 590, 'arrived': False})
        for column, expected in {'outcome': 'missed'}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'arrivals', 't'))

    def test_arrivals_filter(self):
        self.before(8)
        items = query(self.path, 'arrivals', criteria={'ticket': 't'})
        self.assertEqual(1, items['total'])
        self.assertEqual('t', items['items'][0]['ticket'])

    def test_settle_idempotent_retry(self):
        self.before(7)
        body = {'ticket': 't', 'minute': 590, 'arrived': False}
        result = run(self.path, 'settle', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'settle', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_settle_stale_write(self):
        self.before(8)
        self.denied('settle', {'ticket': 't', 'minute': 590, 'arrived': False}, 'outdated', expected=0)

    def test_arrivals_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'arrivals', 't')
        versions = query(self.path, 'arrivals', 't', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_ticket(self):
        self.before(7)
        body = {'ticket': 't', 'minute': 590, 'arrived': False}
        del body['ticket']
        self.denied('settle', body, 'missing')

    def test_out_of_slot_after_5(self):
        self.before(5)
        self.denied('settle', {'ticket': 't', 'minute': 590, 'arrived': True}, 'out_of_slot')

    def test_already_settled_after_8(self):
        self.before(8)
        self.denied('settle', {'ticket': 't', 'minute': 591, 'arrived': False}, 'already_settled')

    def test_too_early_after_6(self):
        self.before(6)
        self.denied('settle', {'ticket': 't', 'minute': 565, 'arrived': False}, 'too_early')
