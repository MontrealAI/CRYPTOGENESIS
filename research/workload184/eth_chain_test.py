"""Independent EL transcript validation with disposable in-memory signatures."""
import unittest
from unittest.mock import patch
from eth_account import Account
from eth_utils import keccak
import rlp
from trie import HexaryTrie
import eth_chain as chain


class TestWire(unittest.TestCase):
    def setUp(self):
        account = Account.create()
        params = dict(type=2, chainId=184184, nonce=0, gas=21000, to=Account.create().address,
                      value=3, maxPriorityFeePerGas=10**9, maxFeePerGas=3*10**9)
        signed = account.sign_transaction(params)
        self.wire = signed.raw_transaction
        self.tx = {k:hex(v) if type(v) is int else v for k,v in params.items()}
        self.tx.update(v=hex(signed.v),r=hex(signed.r),s=hex(signed.s),hash='0x'+signed.hash.hex(),
                       accessList=[],input='0x',**{'from':account.address})
        self.rc = dict(type='0x2',status='0x1',cumulativeGasUsed=hex(21000),logsBloom='0x'+'00'*256,logs=[],
                       transactionHash=self.tx['hash'],gasUsed=hex(21000),effectiveGasPrice=hex(10**9+13))
        self.encoded = b'\x02'+rlp.encode([1,21000,bytes(256),[]])
        txs, rcs = HexaryTrie({}),HexaryTrie({})
        txs[rlp.encode(0)] = self.wire
        rcs[rlp.encode(0)] = self.encoded
        self.block = dict(number='0x40',hash='0x'+keccak(b'header').hex(),transactions=[self.tx['hash']],
                          baseFeePerGas='0xd', gasUsed=hex(21000),
                          transactionsRoot='0x'+txs.root_hash.hex(), receiptsRoot='0x'+rcs.root_hash.hex())
        for item in (self.tx,self.rc):
            item.update(blockNumber='0x40',transactionIndex='0x0',blockHash=self.block['hash'])

    def check(self):
        def get(method,txid):
            return {'eth_getTransactionByHash':self.tx,'eth_getTransactionReceipt':self.rc}[method]
        with patch.object(chain,'encode_header',return_value=b'header'):
            seen = set()
            chain.verify_block(self.block,get,{self.tx['hash']:64},seen)
            self.assertEqual(seen,{self.tx['hash']})

    def test_valid(self):
        self.assertEqual(chain.signed_bytes(self.tx),self.wire)
        self.assertEqual(chain.receipt_bytes(self.rc),self.encoded)
        self.check()

    def test_bad_signer(self):
        self.tx['from'] = self.tx['to']
        self.assertRaises(ValueError,self.check)

    def test_bad_value(self):
        self.tx['value']='0x2'
        self.assertRaises(ValueError,self.check)

    def test_bad_receipt_root(self):
        self.rc['logsBloom']='0x'+'01'*256
        self.assertRaises(ValueError,self.check)

    def test_bad_tx_root(self):
        self.block['transactionsRoot']='0x'+'ff'*32
        self.assertRaises(ValueError,self.check)

    def test_bad_fee(self):
        self.rc['effectiveGasPrice']='0xd'
        self.assertRaises(ValueError,self.check)


if __name__ == '__main__':
    unittest.main()
