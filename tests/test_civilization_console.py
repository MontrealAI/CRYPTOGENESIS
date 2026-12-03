import csv
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from html.parser import HTMLParser
from qualification import civilization_console as console
from qualification.civilization_console_catalog import STANDARD, bi
from qualification.civilization_console_model import Invalid, encode, parse, sha


class Tags(HTMLParser):
    def __init__(self):
        super().__init__(); self.ids=[]; self.hrefs=[]
    def handle_starttag(self, tag, attrs):
        attrs=dict(attrs)
        if 'id' in attrs: self.ids.append(attrs['id'])
        if 'href' in attrs: self.hrefs.append(attrs['href'])


class ConsoleTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.root=Path(temp.name)
        std=self.root/'standard';std.mkdir();source=io.StringIO()
        columns=['id','domain','title','requirement','status','owner_role','provenance']
        writer=csv.writer(source);writer.writerow(columns)
        for i in range(140): writer.writerow([f'test-{i}',f'domain-{i%11}','Fixture','Synthetic requirement','NOT_RUN','','Test only'])
        raw=source.getvalue().encode(); (std/'acceptance_register(1).csv').write_bytes(raw)
        spec=b'Fixture only';(std/'SOVEREIGN_OMEGA_Technical_Specification_v2.md').write_bytes(spec)
        self.patch=patch.dict(STANDARD,{'edition2-register':(sha(raw),len(raw)),'edition2-spec':(sha(spec),len(spec))});self.patch.start(); self.addCleanup(self.patch.stop)
        self.record=console.baseline(self.root,'test','a'*40,'working','2026-12-03T00:00:00Z');self.record_path=self.root/'case.json'
        self.raw=b'{"accepted":true,"amount":7,"name":"<script>untrusted</script>"}\n';(self.root/'actual.json').write_bytes(self.raw)
        self.record['files']['actual']={'path':'actual.json','sha256':sha(self.raw),'bytes':len(self.raw),'kind':'evaluation','origin':'separate-process','title':bi('Test record','Reçu de test')}
        self.ref={'file':'actual','pointer':'/amount','value':7}
        self.obs={'section':'qualification','title':bi('Test <script>','Essai <script>'),'finding':bi('A separate process','Un processus séparé'),'level':'A','origin':'separate-process','outcome':'observed','bindings':[self.ref]};self.record['observations']['test']=self.obs
    def build(self,name='bundle.zip'):
        self.record_path.write_bytes(encode(self.record));return console.build(self.record_path,self.root,self.root/name)
    def test_round_trip_links_immutable_and_deterministic(self):
        a=self.build();b=self.build('second.zip');self.assertEqual(a,b);self.assertEqual(a,self.build());self.assertEqual(a,console.verify(self.root/'bundle.zip',a['sha256']))
        self.assertEqual((a['edition2_originals'],a['deliverables'],len(a['gate_ids'])),(140,20,14))
        with zipfile.ZipFile(self.root/'bundle.zip') as z:
            names=set(z.namelist());parsed={}
            for name in sorted(names):
                if name.endswith('.html'):
                    p=Tags();p.feed(z.read(name).decode());self.assertEqual(len(p.ids),len(set(p.ids)),name);parsed[name]=p
            self.assertEqual(len(parsed),12)
            for name,page in parsed.items():
                for href in page.hrefs:
                    file,_,fragment=href.partition('#');file=file or name;self.assertIn(file,names)
                    if fragment: self.assertIn(fragment,parsed[file].ids)
            self.assertIn(b'&lt;script&gt;',z.read('findings-en.html'))
        self.record['as_of']='2026-12-04T00:00:00Z'
        with self.assertRaisesRegex(Invalid,'different edition'):self.build()
    def test_public_directory_materialization_refuses_existing_target(self):
        result=self.build();destination=self.root/'recovery';archive=self.root/'bundle.zip'
        restored=console.materialize(archive,result['sha256'],destination)
        self.assertEqual(restored['restored_public_files'],3)
        self.assertEqual((destination/'actual.json').read_bytes(),self.raw)
        with self.assertRaisesRegex(Invalid,'fresh directory'):console.materialize(archive,result['sha256'],destination)

    def test_field_substitution_and_boolean_type(self):
        self.ref.update(pointer='/accepted',value=1)
        with self.assertRaisesRegex(Invalid,'typed claim'):self.build()
    def test_journal_and_references_cannot_award_gate(self):
        self.record['files']['actual']['kind']='journal';self.record['gates']['CG-05'].update(status='pass',observations=['test'])
        with self.assertRaisesRegex(Invalid,'source classes'):self.build()
    def test_external_and_internal_boundary(self):
        self.obs['level']='C'
        with self.assertRaisesRegex(Invalid,'Level C'):self.build()
    def test_costs_keep_modeled_prices_typed(self):
        row=self.record['costs']['compute'];row.update(status='modeled',values=[{'unit':bi('scenario units','unités du scénario'),'ref':self.ref}]);self.build()
        row['values']=[]
        with self.assertRaisesRegex(Invalid,'explicit'):self.build('other.zip')
    def test_traversal_and_redirected_originals(self):
        self.record['files']['actual']['path']='../../outside'
        with self.assertRaisesRegex(Invalid,'unsafe'):self.build()
        (self.root/'link').symlink_to(self.root/'actual.json');self.record['files']['actual']['path']='link'
        with self.assertRaises((OSError,Invalid)):self.build()
    def test_unexpected_member_and_wrong_outer_pin(self):
        a=self.build();zpath=self.root/'bundle.zip'
        with self.assertRaisesRegex(Invalid,'outer'):console.verify(zpath,'0'*64)
        with zipfile.ZipFile(zpath,'a') as z:z.writestr(console.file_info('shadow.json'),b'{}')
        with self.assertRaisesRegex(Invalid,'unregistered'):console.verify(zpath,sha(zpath.read_bytes()))
    def test_parser_rejects_ambiguous_json_and_invalid_float(self):
        for raw in (b'{"a":1,"a":2}',b'{"a":NaN}',b'{"a":1e9999}'):
            with self.subTest(raw=raw),self.assertRaises(Invalid):parse(raw)
