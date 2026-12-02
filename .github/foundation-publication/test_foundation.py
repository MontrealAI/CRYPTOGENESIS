"""Exercise resumability and fail-closed publishing without contacting GitHub."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import foundation as f


class Draft:
    def __init__(self):
        self.release = {'id':37, 'name':f.TITLE, 'tag_name':f.TAG, 'prerelease':True, 'draft':True,
                        'target_commitish':f.SOURCE, 'immutable':False, 'body':f.notes()}
        self.assets = {}
        self.events = []
        self.immutable = True
        self.other = []
        self.tag = f.SOURCE
        self.visible = True
        self.new_id = None

    def api(self, path, *, method='GET', body=None, upload=None, missing=False):
        if method == 'GET':
            if path.startswith('releases?'):
                return ([self.release.copy()] if self.visible else []) + self.other
            if path.startswith('releases/tags/'):
                return self.release.copy() if self.visible else None
            if path == 'releases/37':
                return self.release.copy()
            if path.startswith('git/ref/tags/'):
                return {'object':{'type':'commit','sha':self.tag}} if self.tag else None
            if path.startswith('releases/37/assets?'):
                return list(self.assets.values())
        if method == 'POST' and path == 'releases':
            assert not self.visible and self.tag is None
            assert body == {'tag_name':f.TAG,'target_commitish':f.SOURCE,'name':f.TITLE,'body':f.notes(),
                            'draft':True,'prerelease':True,'make_latest':'false'}
            self.events.append(('create',37))
            self.visible = True
            return self.release.copy() | {'id':self.new_id or 37}
        if method == 'POST' and upload:
            name = upload.name
            if name in self.assets:
                raise AssertionError('attempted overwrite')
            self.events.append(('attach', name))
            row = {'id':len(self.assets)+1,'name':name,'state':'uploaded','digest':'sha256:'+f.digest(upload),'size':upload.stat().st_size}
            self.assets[name] = row
            return row
        if method == 'PATCH' and path == 'releases/37':
            assert body == {'draft':False,'prerelease':True,'make_latest':'false','target_commitish':f.SOURCE,'tag_name':f.TAG}
            self.events.append(('publish',len(self.assets)))
            self.release.update(draft=False,immutable=self.immutable,tag_name=body['tag_name'])
            self.tag = body['target_commitish']
            return self.release.copy()
        raise AssertionError((method,path))


class PublicationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.checks = {}
        for name in f.expected():
            data = name.encode()
            (self.directory/name).write_bytes(data)
            self.checks[name] = sha256(data).hexdigest()
        self.service = Draft()
        for mocker in (patch.object(f,'api',self.service.api),patch.object(f,'expected',return_value=self.checks)):
            mocker.start()
            self.addCleanup(mocker.stop)

    def test_resume_then_publish_only_after_remote_digests(self):
        item = next(iter(self.directory.iterdir()))
        self.service.api('test',method='POST',upload=item)
        f.publish(self.directory,37,finish=False)
        self.assertEqual(len(self.service.events),15)
        self.assertTrue(self.service.release['draft'])
        f.publish(self.directory,37,finish=True)
        self.assertEqual(self.service.events[-1],('publish',15))
        f.publish(self.directory,37,finish=True)
        self.assertEqual(len(self.service.events),16)

    def test_zero_matching_api_release_creates_and_reconciles_single_id(self):
        self.service.visible = False
        self.service.tag = None
        unrelated = {'id':12,'name':'Other historical release','tag_name':'historic'}
        self.service.other = [unrelated.copy()]
        f.publish(self.directory,None,finish=True)
        self.assertEqual(self.service.events[0],('create',37))
        self.assertEqual(self.service.events[-1],('publish',15))
        self.assertEqual(self.service.other,[unrelated])
        f.publish(self.directory,None,finish=True)
        self.assertEqual(len(self.service.events),17)

    def test_missing_selected_id_and_existing_tag_cannot_create(self):
        self.service.visible = False
        with self.assertRaisesRegex(ValueError,'unique'):
            f.publish(self.directory,99,finish=True)
        with self.assertRaisesRegex(ValueError,'occupied'):
            f.publish(self.directory,None,finish=True)
        self.assertEqual(self.service.events,[])

    def test_different_post_creation_listed_id_prevents_upload(self):
        self.service.visible = False
        self.service.tag = None
        self.service.new_id = 88
        with self.assertRaisesRegex(ValueError,'unique'):
            f.publish(self.directory,None,finish=True)
        self.assertEqual(self.service.events,[('create',37)])

    def test_temporary_official_draft_alias_is_renamed_only_at_publication(self):
        self.service.tag = None
        self.service.release['tag_name'] = f.DRAFT_ALIAS
        f.publish(self.directory,37,finish=False)
        self.assertEqual(self.service.release['tag_name'],f.DRAFT_ALIAS)
        f.publish(self.directory,37,finish=True)
        self.assertEqual(self.service.release['tag_name'],f.TAG)
        self.assertEqual(self.service.tag,f.SOURCE)

    def test_divergent_attachment_aborts_before_any_writes(self):
        item=next(iter(self.directory.iterdir()))
        self.service.api('test',method='POST',upload=item)
        self.service.assets[item.name]['digest']='sha256:'+'0'*64
        with self.assertRaisesRegex(ValueError,'attachment differs'):
            f.publish(self.directory,37,finish=True)
        self.assertEqual(len(self.service.events),1)

    def test_fail_closed_for_changed_tag_and_duplicate_release(self):
        self.service.tag = '0'*40
        with self.assertRaisesRegex(ValueError,'tag differs'):
            f.publish(self.directory,37,finish=True)
        self.service.tag = f.SOURCE
        self.service.other = [self.service.release|{'id':38}]
        with self.assertRaisesRegex(ValueError,'unique'):
            f.publish(self.directory,37,finish=True)
        self.assertEqual(self.service.events,[])

    def test_final_published_flag_checked(self):
        self.service.immutable = False
        with self.assertRaisesRegex(ValueError,'immutable prerelease'):
            f.publish(self.directory,37,finish=True)
        self.assertEqual(self.service.events[-1],('publish',15))


if __name__ == '__main__':
    unittest.main()
