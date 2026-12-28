"""Run with python -m unittest qualification.prague.developer.test_batch"""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from cryptogenesis.codec import canonical
from .rpc import LocalTest, rpc


def req(method, i=1, params=None):
    return dict(jsonrpc='2.0', id=i, method=method, params=[] if params is None else params)


class BatchTests(TestCase):
    def setUp(self):
        self.service = LocalTest.__new__(LocalTest)
        self.service.history = SimpleNamespace(ledger=lambda: SimpleNamespace(height=3))
        view = rpc.CheckpointView.__new__(rpc.CheckpointView)
        self.service.index = SimpleNamespace(view=view, blocks={3:dict(transactions=[], number='0x3')})
        self.service.account = '0x'+'11'*20
        self.service.filters = {}
        self.service.next_filter = 1
        self.service.send = Mock(side_effect=AssertionError('must not submit'))

    def send(self, rows):
        return self.service.dispatch(canonical(rows))

    def test_extensions_and_errors(self):
        rows = [req('eth_accounts'),req('eth_getBlockByNumber',2,['0x3',False]),
                req('eth_getBlockByNumber',3,['0x3']),None,req([],5)]
        answers = self.send(rows)
        self.assertEqual(answers[0]['result'], [self.service.account])
        self.assertEqual(answers[1]['result']['number'], '0x3')
        self.assertIn('error', answers[2])
        self.assertEqual([a['error']['code'] for a in answers[3:]], [-32600,-32600])

    def test_batch_cannot_mutate(self):
        rows = [req('eth_sendTransaction',1,[{}]),req('sovereign_sendReviewed',2,[{},{}]),
                req('eth_newBlockFilter',3),req('eth_sendRawTransaction',4,['0x01'])]
        self.assertTrue(all(a['error']['code']==-32601 for a in self.send(rows)))
        self.assertEqual(self.service.filters,{})
        self.service.send.assert_not_called()
        self.assertEqual(self.send(rows[2])['result'],'0x1')
        self.assertEqual(self.send([req('eth_uninstallFilter',1,['0x1'])])[0]['error']['code'],-32601)
        self.assertIn('0x1',self.service.filters)

    def test_limits_before_dispatch(self):
        self.assertEqual(self.send([])['error']['code'],-32600)
        for rows in ([req('eth_accounts')]*17, [req('eth_call')]*3,
                     [req('eth_estimateGas'),req('sovereign_quote')],
                     [req('sov_getTokenBalanceUnits'),req('eth_call')]):
            self.assertEqual(self.send(rows)['error']['code'],-32005)
        self.assertEqual(self.service.dispatch(b' '*(rpc.MAX_REQUEST+1))['error']['code'],-32005)
        self.assertEqual(self.service.dispatch(b'{')['error']['code'],-32700)

    def test_returns_revert_bytes(self):
        self.service.index.view._dispatch_request = Mock(return_value=rpc.error_response(1,rpc.RpcError(3,'Execution reverted','0x1234')))
        row = req('eth_call',1,[{},'latest'])
        self.assertEqual(self.send(row)['error']['data'],'0x1234')
        self.assertEqual(self.send([row])[0], self.send(row))
