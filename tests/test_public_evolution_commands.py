from base64 import b64encode
from hashlib import sha256
import inspect
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import evolution_constitution as constitution
from cryptogenesis import peer_wire
from cryptogenesis.codec import canonical
from qualification import upstream_discovery as discovery, upstream_investigation as investigation
from qualification.upstream_catalogue import SCOPES


class PublicObservationTest(unittest.TestCase):
    def test_replay_from_retained_bytes_and_separate_ast(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            before = b'class Thing:\n    def value(self): return 1\n'
            after = b'class Thing:\n    def value(self): return 2\n    def measure(self): return 1\n'
            revisions = [('a'*40,discovery.blob(before),before),('b'*40,discovery.blob(after),after)]
            receipt = discovery.observe(root,'economics',revisions,'selected-git-checkout')
            result = investigation.investigate(root,receipt)
            self.assertTrue(result['declaration_projection_agrees'])
            self.assertEqual(result['qualified_added'],['Thing.measure'])
            self.assertEqual(result['qualified_ast_modified'],['Thing','Thing.value'])
            view = discovery.console_record(root,receipt)
            self.assertEqual(view['projection']['added'],['measure'])
            source = root/'bodies'/(view['source_digests'][0]+'.bin')
            source.write_bytes(after)
            with self.assertRaisesRegex(ValueError,'pinned bytes'):
                discovery.verify(root,receipt)

    def test_api_pairs_selected_commits_with_exact_path_and_file_object(self):
        scope = SCOPES['ai']
        body = b'message Alpha {}'
        commits = [{'sha':'b'*40},{'sha':'a'*40}]
        entry = {'type':'file','encoding':'base64','size':len(body),'path':scope.path,
                 'sha':discovery.blob(body),'content':b64encode(body).decode()}
        addresses = []
        def fetch(url, bound):
            addresses.append(url)
            return commits if '/commits?' in url else entry
        rows = list(discovery.read_api(scope,fetch))
        self.assertEqual(rows[0],('a'*40,entry['sha'],body))
        self.assertTrue(addresses[2].endswith('b'*40))
        with TemporaryDirectory() as directory:
            bad = [(rows[0][0], '0'*40,body),rows[1]]
            with self.assertRaisesRegex(ValueError,'identity'):
                discovery.observe(Path(directory),'ai',bad,'github-https')
        with self.assertRaisesRegex(ValueError,'population'):
            discovery.comparison(scope,[b'// no declarations',body])


class PublicConstitutionTest(unittest.TestCase):
    def test_predecessor_classifier_and_all_protected_domains(self):
        self.assertEqual(sha256(inspect.getsource(constitution.review).strip().encode()).hexdigest(),constitution.CLASSIFIER_SHA256)
        pin = constitution.pin()
        for domain in constitution.PROTECTED:
            with self.subTest(domain):
                with self.assertRaises(ValueError):
                    constitution.review(pin,pin,changes=[domain],action='ordinary')
        with self.assertRaises(ValueError):
            constitution.review(pin,pin,changes=['storage'],action='constitutional')
        stop = constitution.review(pin,pin,changes=['local-admission'],action='emergency-stop')
        self.assertEqual(stop['outcome'],'local-operator-may-stop-intake')

    def test_read_only_peer_wire_binds_enrolled_descriptor_and_lookup(self):
        from io import BytesIO
        selected = b'a'*peer_wire.PIN_BYTES
        path = b'/status'
        class Socket:
            def __init__(self, data):
                self.input = BytesIO(data)
                self.written = bytearray()
            def recv(self, n):
                return self.input.read(n)
            def sendall(self, data):
                self.written.extend(data)
        raw = canonical({'height':7})
        frame = selected + bytes([len(path)]) + path
        wire = Socket(frame)
        self.assertTrue(peer_wire.serve(wire,selected,lambda endpoint: raw if endpoint == path.decode() else None))
        self.assertEqual(wire.written,len(raw).to_bytes(4,'big') + raw)
        self.assertFalse(peer_wire.serve(Socket(frame),b'b'*peer_wire.PIN_BYTES,lambda _: raw))


if __name__ == '__main__':
    unittest.main()
