"""Convey the previously licensed raw customer body and declared framing over a measured stream."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
from .catalogs import create_case,certify_recovered
from .common import data,file_hash,require,save
from .meter import fetch
from .portable_sources import open_projection


def recheck(packet,paid_receipt):
    s=open_projection(packet/'corpus');location=packet/'stages/FC-C';r=data(location/'technical-report.json');old=r['results'][0]['physical'];signed=data(location/'FC-C.json');paid=data(paid_receipt)
    require(paid['original_FC_C_sha256']==file_hash(location/'FC-C.json') and paid['registered_solver_sha256']==signed['instrument_sha256'] and paid['holder_right']['licence_active'] and paid['holder_right']['operation_sequence']==1,'actual earned operating entitlement missing')
    with TemporaryDirectory() as d:
        root=Path(d)/'case';c,_=create_case(s,'FC-C',0,bytes.fromhex(r['stage_reveal_hex']),root);plan=data(location/'cases'/c['case_id']/'candidate-plan.json');local=fetch(c,plan,root,Path(d)/'output',old['exact_minimum_bytes'],local_stream=True);native=certify_recovered(root,Path(d)/'output',c)
        measured=sum(x['local_application_stream']['actually_received_stream_bytes'] for x in local['ranges']);require(measured==old['billed_bytes'] and local['delivery_sha256']==old['delivery_sha256'],'actual local frames or native delivery differ from originally assessed contractual size')
    return {'schema':'sovereign.civilization.framed-customer-reconstruction.v1','native_licensed_prior_sha256':file_hash(paid_receipt),'stage_receipt_sha256':file_hash(location/'FC-C.json'),'actual_app_stream_bytes':measured,'physical_body_bytes':local['body_bytes'],'serialized_framing_bytes':local['headers'],'owned_received_output_bytes':local['output_bytes'],'native':native,'frames':local['ranges'],'measurement_boundary':'Four actual local application frames. The original funded receipt used actual file-range reads and contract-declared framing. IP, TLS and carrier overhead, a WAN site, and a second sale were not observed.'}

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('--packet',required=True,type=Path);p.add_argument('--paid-receipt',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();save(a.output,recheck(a.packet,a.paid_receipt))
