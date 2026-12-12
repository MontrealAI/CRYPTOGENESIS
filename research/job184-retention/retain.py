"""Private TEST arm adapter. Creation only. Never resumes a history or exports a signer."""
from contextlib import contextmanager
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import re
import stat
from unittest.mock import patch

from cryptogenesis import backup, codec, ledger, wallet
from cryptogenesis.wallet_storage import sync_directory

INPUTS = {"545e40fd3f4d51c6149e15fef5b368d188bb002040e135b40c10288079c3b36d",
          "96140e617853fc365ad7e9d72c3b25c14be82fe2a5c72c234a52bdbb3ab52f5d"}


def need(test, why):
    if not test:
        raise ValueError(why)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def persistent(root):
    """Reject volatile local mounts. External storage assurance remains required."""
    records = Path("/proc/self/mountinfo").read_text().splitlines()
    matches = []
    for record in records:
        before,after = record.split(" - ",1)
        mount = Path(re.sub(r"\\([0-7]{3})", lambda m:chr(int(m[1],8)), before.split()[4]))
        if root.is_relative_to(mount):
            matches.append((len(mount.parts),after.split()[0]))
    need(matches and max(matches)[1] not in {"tmpfs","ramfs","overlay","devtmpfs"},
         "persistent operator volume required")


@contextmanager
def private_arm(root, handle):
    root = Path(root)
    need(root.is_absolute() and root.resolve(strict=True)==root and
         re.fullmatch(r"[a-f0-9]{64}",handle),"noncanonical TEST reservation or path")
    fd = os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        need(st.st_uid==os.getuid() and stat.S_IMODE(st.st_mode)==0o700,"owner-only directory required")
        persistent(root)
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        os.mkdir(handle,0o700,dir_fd=fd)  # never adopt even a partial earlier attempt
        os.fsync(fd)
        work = root/handle
        wallet.write_json(work/"started.json",dict(lease=handle,network="TEST",resume=False))
        yield work
        wallet.write_json(work/"returned.json",dict(lease=handle,authority=False))
    finally:
        os.close(fd)  # no deletion on either path


def seal_keys(folder, name, keys, crypto, passphrase):
    need(set(keys)==set(ledger.PQ_ONLY_ALGORITHMS),"incorrect TEST wallet families")
    path = folder/(sha256(name.encode()).hexdigest()+".enc")
    # Existing Argon2id and authenticated wallet backup format. No plaintext file.
    encrypted = backup._seal(codec.canonical(wallet.wallet_document(keys)),passphrase)
    wallet.write_json(path,encrypted)
    saved = wallet.read_json(path)
    restored = wallet.validate_wallet(backup._open(saved,passphrase),crypto)
    need(restored == keys and stat.S_IMODE(path.stat().st_mode)==0o600,"wallet readback failed")
    return dict(name=name, file=path.name, encrypted_sha256=digest(path),
                policy=ledger.make_policy(restored.values()))


def freeze(work, pools, geneses, phrase):
    need([p.slot for p in pools]==[0,1] and len(geneses)==2,"expected both original pool slots")
    need(geneses==wallet.read_json(work/"history"/"geneses.json"),"unbound genesis")
    with (work/"history"/"geneses.json").open("rb") as source:
        os.fsync(source.fileno())
    sync_directory(work/"history")
    identities = []
    for pool in pools:
        need(pool.private == work/f"private-{pool.slot}" and pool.journals == pool.private/"votes"
             and set(pool.roles)<=pool.keys.keys() and len(pool.roles)==9,"unexpected signer scope")
        folder = pool.private/"retained"
        folder.mkdir(mode=0o700)
        rows = [seal_keys(folder,k,v,pool.crypto,phrase) for k,v in sorted(pool.keys.items())]
        for row in rows:
            role = row["name"]
            if role in pool.roles:
                need(row["policy"] == pool.policies[role],"changed validator policy")
        wallet.write_json(folder/"inventory.json",dict(slot=pool.slot,held=rows))
        identities.append(digest(folder/"inventory.json"))
        sync_directory(pool.journals)
        sync_directory(pool.private)
    wallet.write_json(work/"genesis-bound.json",dict(
        genesis_sha256=digest(work/"history"/"geneses.json"),slots=identities,resume=False))
    sync_directory(work)


def before_vote(work, body):
    """Persist the exact public body including ordered authorized intents, before journal votes."""
    chain = sha256(body["chain_id"].encode()).hexdigest()
    height = body["height"]
    need(type(height) is int and height>0 and (work/"genesis-bound.json").is_file(),"unbound proposal")
    path = work/f"proposal-{chain}-{height}.json"
    raw = codec.canonical(body)
    try:
        wallet.write_json(path,body)
    except FileExistsError:
        pass
    need(codec.canonical(wallet.read_json(path)) == raw,"conflicting TEST proposal")
    return ledger.block_id(body)


@contextmanager
def retain(arm, root, handle, passphrase, confirm):
    """Wrap one already-admitted, single-process arm inside its existing clock hooks.

    confirm is the operator's authenticated local reservation and exclusive custody
    checker. It must raise or return False unless all bindings and storage are valid.
    No default acceptance, scheduling, approval or recovery path is provided.
    """
    driver = digest(Path(arm.__file__))
    need(driver in INPUTS,"unknown arm")
    backup._passphrase(passphrase)
    root = Path(root)
    need(confirm(root,handle,driver) is True,"no authenticated local custody")
    prepare,add = arm.busy.prepare,arm.LiveRoutes.add
    publish = arm.c.proof_components.publish
    with private_arm(root,handle) as work:
        armed = False
        used = False

        @contextmanager
        def retain_directory():
            nonlocal used
            need(not used,"one arm per lease")
            used = True
            yield str(work)

        def setup(pools, spec, geneses, seed):
            nonlocal armed
            need(used and not armed,"wrong preparation order")
            freeze(work,pools,geneses,passphrase)
            armed = True
            return prepare(pools,spec,geneses,seed)

        def admit(routes, body):
            need(armed and body["chain_id"]==routes.ledger.chain_id,"wrong TEST chain")
            result = add(routes,body)
            need(before_vote(work,body)==result,"different admitted commitment")
            return result

        def keep_components(path, prepared, **kw):
            # Setup can prune its exported seal after compression. Keep an
            # independent durable public copy inside the private reservation.
            p = Path(path)
            for slot in (0,1):
                if p.parent == work/f"public-{slot}"/"seals":
                    publish(work/f"private-{slot}"/"certified"/p.name,prepared)
                    break
            return publish(path,prepared,**kw)

        with (patch.object(arm,"TemporaryDirectory",retain_directory),
              patch.object(arm.c.proof_components,"publish",keep_components),
              patch.object(arm.busy,"prepare",setup),patch.object(arm.LiveRoutes,"add",admit)):
            yield work
            need(used and armed,"arm bypassed local custody")
