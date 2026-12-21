"""Read-only #308 CLI; requires independently pinned provider/disk fence."""
import argparse,json,os,sqlite3,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
if __name__=="__main__":
    from pinned_stock_bootstrap import attach_stock_baseline
    try: attach_stock_baseline()
    except Exception: sys.exit("HOLD: exact inactive native stock could not be loaded.")
from exact_id_evidence import CAP,RT,need,read,reference,stock_wal
def main():
    p=argparse.ArgumentParser()
    for n in ("kit","stock_controller","wal_source","review","stage","plan"):
        p.add_argument(n,type=Path)
    p.add_argument("plan_sha");p.add_argument("location",type=Path)
    p.add_argument("seat_or_pins")
    a=p.parse_args()
    try:
        sys.path[:0]=[str(a.stock_controller),str(Path(__file__).resolve().parent)]
        import reconcile_guest
        stock=reconcile_guest.load_stock(a.kit)
        from field_driver import read_review
        from cryptogenesis.codec import loads
        md,g,wp,roster=read_review(a.review)
        cfg=stock["commission"](roster)
        need(md["runtime"]==RT and md["chain_id"]==cfg["chain"] and md["witness_policy_pin"]==cfg["pin"]
             and cfg["genesis"]==g and cfg["policy"]==wp)
        plan=loads(read(a.plan,65536,a.plan_sha))
        h=plan["h2_pins"]
        def b(n,d): return read(a.stage/n,CAP,d)
        def optional(n,d): return None if d is None else b(n,d)
        third=plan["h3"] or {}
        ref=reference(cfg,roster,plan,a.plan_sha,b("h1-seal.json",h["h1_raw_sha256"]),
            b("h2-seal.json",h["h2_raw_sha256"]),b("retained.json",h["h2_retained_sha256"]),
            optional("renewed.json",plan["renewed_sha256"]),optional("h3-seal.json",third.get("seal_sha256")),
            optional("h3-checkpoint.json",third.get("checkpoint_sha256")),crypto=stock["c"])
        need(ref["bindings"]==md["seat_bindings"])
        from qualification.unified_network import verify_certified
        from qualification.unified_rules import StandardNativeLedger
        from pending_round_preflight import preflight_mount
        from pending_kernel_mount import mounts
        mount=a.location
        need(mount==mount.resolve(strict=True) and mount.is_mount() and
             os.statvfs(mount).f_flag & os.ST_RDONLY)
        def mount_snapshot():
            table=mounts(Path("/proc/self/mountinfo").read_text())
            hit=[r for r in table if r.target==str(mount)]
            need(len(hit)==1 and hit[0].root=="/" and hit[0].fs=="ext4"
                 and {"ro","nodev","nosuid","noexec"}<=hit[0].mount_opts
                 and "ro" in hit[0].fs_opts and hit[0].fs_opts&{"noload","norecovery"}
                 and sum(r.dev==hit[0].dev for r in table)==1)
            return hit[0],mount.stat().st_dev
        before=mount_snapshot()
        genesis=StandardNativeLedger(cfg["genesis"],stock["c"])
        h1=verify_certified(genesis,loads(b("h1-seal.json",h["h1_raw_sha256"]),max_bytes=ref["cap"]))
        h2=verify_certified(h1,loads(b("h2-seal.json",h["h2_raw_sha256"]),max_bytes=ref["cap"]))
        snap,owned=stock_wal(a.wal_source)
        result=preflight_mount(mount,a.seat_or_pins,ref,h2,snap,owned)
        need(mount_snapshot()==before)
        print(json.dumps(result,sort_keys=True,separators=(",",":")))
    except (ValueError,KeyError,TypeError,AttributeError,OSError,sqlite3.Error):
        sys.exit("HOLD: authoritative readback missing or not verifiable; no resubmission decision.")

if __name__=="__main__":
    if sys.argv[1:]==["--verify-stock-only"]:
        from pinned_stock_bootstrap import verify_stock_only
        verify_stock_only()
        sys.exit(0)
    main()