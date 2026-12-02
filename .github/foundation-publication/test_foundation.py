"""Exercise resumability and fail-closed publishing without contacting GitHub."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import foundation as f


ID = f.RELEASE_ID


class Draft:
    def __init__(self):
        self.release = {'id':ID, 'author':{'login':'MontrealAI'}, 'name':f.TITLE, 'tag_name':f.TAG, 'prerelease':True, 'draft':True,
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
                return self.release.copy() if self.visible and (self.release['draft'] is False or self.tag) else None
            if path == f'releases/{ID}':
                return self.release.copy()
            if path.startswith('git/ref/tags/'):
                return {'object':{'type':'commit','sha':self.tag}} if self.tag else None
            if path.startswith(f'releases/{ID}/assets?'):
                return list(self.assets.values())
        if method == 'POST' and upload:
            name = upload.name
            if name in self.assets:
                raise AssertionError('attempted overwrite')
            self.events.append(('attach', name))
            row = {'id':len(self.assets)+1,'name':name,'state':'uploaded','digest':'sha256:'+f.digest(upload),'size':upload.stat().st_size}
            self.assets[name] = row
            return row
        if method == 'PATCH' and path == f'releases/{ID}':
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
        f.publish(self.directory,ID,finish=False)
        self.assertEqual(len(self.service.events),15)
        self.assertTrue(self.service.release['draft'])
        f.publish(self.directory,ID,finish=True)
        self.assertEqual(self.service.events[-1],('publish',15))
        f.publish(self.directory,ID,finish=True)
        self.assertEqual(len(self.service.events),16)

    def test_no_global_listing_or_draft_creation_for_returned_numeric_id(self):
        self.service.visible = False
        self.service.tag = None
        f.publish(self.directory,None,finish=True)
        self.assertEqual(len(self.service.events),16)
        self.assertEqual(self.service.events[-1],('publish',15))
        with self.assertRaisesRegex(ValueError,'owner-confirmed'):
            f.publish(self.directory,ID+1,finish=True)

    def test_changed_ownership_is_rejected(self):
        self.service.release['author'] = {'login':'another-owner'}
        with self.assertRaisesRegex(ValueError,'owner'):
            f.publish(self.directory,ID,finish=True)
        self.assertEqual(self.service.events,[])

    def test_temporary_official_draft_alias_is_renamed_only_at_publication(self):
        self.service.tag = None
        self.service.release['tag_name'] = f.DRAFT_ALIAS
        f.publish(self.directory,ID,finish=False)
        self.assertEqual(self.service.release['tag_name'],f.DRAFT_ALIAS)
        f.publish(self.directory,ID,finish=True)
        self.assertEqual(self.service.release['tag_name'],f.TAG)
        self.assertEqual(self.service.tag,f.SOURCE)

    def test_divergent_attachment_aborts_before_any_writes(self):
        item=next(iter(self.directory.iterdir()))
        self.service.api('test',method='POST',upload=item)
        self.service.assets[item.name]['digest']='sha256:'+'0'*64
        with self.assertRaisesRegex(ValueError,'attachment differs'):
            f.publish(self.directory,ID,finish=True)
        self.assertEqual(len(self.service.events),1)

    def test_fail_closed_for_changed_tag_and_different_public_release(self):
        self.service.tag = '0'*40
        with self.assertRaisesRegex(ValueError,'tag differs'):
            f.publish(self.directory,ID,finish=True)
        self.service.tag = f.SOURCE
        self.service.tag = f.SOURCE
        with patch.object(f,'api',side_effect=lambda path, **kwargs: {'id':ID+1}
                          if path.startswith('releases/tags/') else self.service.api(path,**kwargs)):
            with self.assertRaisesRegex(ValueError,'another release'):
                f.publish(self.directory,ID,finish=True)
        self.assertEqual(self.service.events,[])

    def test_final_published_flag_checked(self):
        self.service.immutable = False
        with self.assertRaisesRegex(ValueError,'immutable prerelease'):
            f.publish(self.directory,ID,finish=True)
        self.assertEqual(self.service.events[-1],('publish',15))


if __name__ == '__main__':
    unittest.main()
