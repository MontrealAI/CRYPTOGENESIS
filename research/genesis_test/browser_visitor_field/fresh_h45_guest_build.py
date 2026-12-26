"""Offline adapter for measured H3 guest sources. No guest command executes here."""
from hashlib import sha256

ASSEMBLY="b6037817ccfc34cc65f30e5bd1d56988a45f2a93a33227940c563ca0d6d060b5"
BOOT="b09df1b4969fc5e51d5cfa9b52b6654997c841be51cde82c9d1e859a4b680c55"


def checked(raw,pin):
    if sha256(raw).hexdigest()!=pin:
        raise ValueError("unmeasured base")
    return raw.decode()


def once(src,old,new):
    if src.count(old)!=1:
        raise ValueError("unexpected source structure")
    return src.replace(old,new)


def build(assembly,bootstrap):
    a=checked(assembly,ASSEMBLY)
    a=once(a,"from payment_seat_mount import PaymentMount",
        "from fresh_h45_seat import FreshSeat\nfrom fresh_h45_binding import consume_phase, bind_active\nfrom fresh_h45_receipts import scope as sponsor_scope")
    a=once(a,"def serve_original(","def serve_fresh(")
    a=once(a,"read_operator_barrier, read_observed_payment, claim_once",
           "read_operator_barrier, read_phase, authority, claim_once")
    start=a.index("    def lookup_id():")
    end=a.index("    def auth_barrier():",start)
    a=a[:start]+'''    ensure(set(authority)=={"plan","decision","rows","ttl"},"incomplete fresh authority")
    plan,decision=authority["plan"],authority["decision"]
    ttl=authority["ttl"]
    active,bound=bind_active(plan,decision,scope["decision"],authority["rows"],int(time.time()))
    ensure(active==scope and digest(sponsor_scope(funded,ttl))==plan["sponsor_scope"]
           and decision["retained"]==cfg["retained_pin"]
           and plan["seats"][seat]["binding"]==cfg["binding"]
           and plan["seats"][seat]["approval"]==cfg["approval_pin"],"wrong fresh binding")

    def lookup_phase(height):
        window()
        return consume_phase(scope,seat,height,read_phase(height))

'''+a[end:]
    a=once(a,"        return barrier[\"reports\"]",
           '        ensure(barrier==bound,"independent report barrier changed")\n        return barrier["reports"]')
    a=once(a,"b=PaymentMount(","b=FreshSeat(")
    a=once(a,'funded_wallet=funded["grant_account"],chain=prof["chain"],payment_id_lookup=lookup_id',
           'funded=funded,ttl=ttl,observe_phase=lookup_phase')
    b=checked(bootstrap,BOOT)
    b=once(b,'re.fullmatch("[a-z_][a-z0-9_]*','re.fullmatch(r"[a-z_][a-z0-9_]*')
    b=once(b,"read_original_preflight, serve_original","read_original_preflight, serve_fresh")
    b=once(b,"return serve_original(","return serve_fresh(")
    b=once(b,'read_observed_payment=lambda:parse(exact_file(operator/"observed-payment.json",4096)),',
        '''authority=parse(exact_file(operator/"fresh-authority.json",65536)),
        read_phase=lambda height:parse(exact_file(operator/f"observed-{height}.json",4096)),''')
    b=once(b,'h4-attach-{run}', 'fresh-h45-attach-{run}')
    b=once(b,'--approved-provider-bootstrap','--approved-fresh-h45-bootstrap')
    b=once(b,'{"payment_guest_assembly.py","owner_local_h4.py","payment_edge_h3.py",',
        '''{"fresh_h45_seat.py","fresh_h45_binding.py","fresh_h45_provider.py",
           "fresh_h45_receipts.py","payment_h4_report_barrier.py","payment_provider_gate.py",
           "payment_guest_assembly.py","owner_local_h4.py","payment_edge_h3.py",''')
    files={"payment_guest_assembly.py":a.encode(),"payment_guest_bootstrap.py":b.encode()}
    for name,raw in files.items():
        compile(raw,name,"exec")
    return files
