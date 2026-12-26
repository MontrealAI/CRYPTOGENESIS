"""Framework-neutral, inactive public visitor request boundary; never binds sockets."""
from base64 import b32encode
from hashlib import sha256
from types import MappingProxyType
from time import time
from urllib.parse import urlsplit
import json
import re

from cryptogenesis.codec import canonical
from public_visitor_admission import PublicVisitorAdmission, digest, require

H = re.compile(r"[a-f0-9]{64}")
CID = re.compile(r"b[a-z2-7]{58}")
ASSET = re.compile(r"runtime/[A-Za-z0-9._/-]+")
FRONT = {"index.html","fr.html","verify.js","local.mjs","entrance.mjs","journey.mjs","wallet.mjs"}
BLOB_CSP = "default-src 'none'; script-src 'self' blob: 'wasm-unsafe-eval'; connect-src 'self'; object-src 'none'"


def hexsha(raw):
    return sha256(raw).hexdigest()


def raw_cid(raw):
    return "b"+b32encode(b"\x01\x55\x12\x20"+sha256(raw).digest()).decode().lower().rstrip("=")


def json_input(raw):
    def distinct(items):
        result = {}
        for key, value in items:
            require(key not in result)
            result[key] = value
        return result
    def refuse(_):
        raise ValueError("invalid JSON")
    return json.loads(raw, object_pairs_hook=distinct, parse_constant=refuse)


class PublicVisitorApplication:
    def _binding(self, profile, admission, url):
        require(type(admission) is PublicVisitorAdmission)
        require(profile["mode"]=="disposable-visitor-application-v1")
        require(url.scheme=="https" and url.hostname=="127.0.0.1" and url.port is not None
                and profile["origin"]==f"https://127.0.0.1:{url.port}")

    """Exact, explicitly enabled disposable profile + pinned assets + curated proof feed.

    Verification, rendering, HTTP buffering, and operational authority remain
    separate. The only state-changing binding is the existing native admission.
    """
    def __init__(self, *, profile, expected_profile_sha256, assets, admission, snapshot, historical_cid=None, enabled=False):
        require(enabled is True)
        require(type(profile) is dict and set(profile)=={"mode","origin","chain","room","assets_sha256"})
        require(digest(profile)==expected_profile_sha256)
        url = urlsplit(profile["origin"])
        self._binding(profile,admission,url)
        require(profile["chain"]==admission.journal.chain_id and H.fullmatch(profile["room"]))
        require(type(assets) is dict and FRONT <= assets.keys()
                and all(type(k) is str and type(v) is bytes and
                        (k in FRONT or ASSET.fullmatch(k) and all(seg not in ("", ".", "..") for seg in k.split("/")))
                        for k,v in assets.items()))
        pins={name:hexsha(raw) for name,raw in assets.items()}
        require(digest(pins)==profile["assets_sha256"])
        self.origin=profile["origin"]
        self.host=url.netloc
        self.chain=profile["chain"]
        self.room=profile["room"]
        self.assets=MappingProxyType(dict(assets))
        self.pins=MappingProxyType(pins)
        self.admission=admission
        require(callable(snapshot) and (historical_cid is None or callable(historical_cid)))
        self.snapshot=snapshot
        # Trusted composition only. Both lookup paths must pass the same live
        # feed and hash checks; a retained CID can never become current authority.
        self.historical_cid=historical_cid

    def _feed(self):
        raw, objects = self.snapshot()
        require(type(raw) is bytes and len(raw)<=16384 and type(objects) is dict)
        body=json_input(raw)
        require(type(body) is dict and set(body)=={"schema","entries"}
                and body["schema"]=="node-native-feed-2" and type(body["entries"]) is list
                and len(body["entries"])==1)
        item=body["entries"][0]
        live=self.admission.view()
        require(type(item) is dict and set(item)=={"chain","height","cid","tip","ids"}
                and item["chain"]==self.chain and type(item["height"]) is int
                and item["height"]==live.height and item["tip"]==live.tip
                and type(item["cid"]) is str and CID.fullmatch(item["cid"])
                and type(item["ids"]) is list
                and all(type(x) is str and H.fullmatch(x) for x in item["ids"]))
        # Feed hints and object bytes are never finality. Browsers rehash and replay.
        require(raw_cid(objects[item["cid"]])==item["cid"])
        # A cached verified snapshot can outlive its witness lease even at
        # an unchanged height. Bind current reads and writes to that lease.
        chunk=json_input(objects[item["cid"]])
        witness=chunk["checkpoints"]
        require(chunk["height"]==live.height and raw_cid(objects[witness])==witness)
        statement=json_input(objects[witness])["statement"]
        require(statement["chain_id"]==self.chain and statement["height"]==live.height
                and statement["block_id"]==live.tip
                and type(statement["issued_at"]) is type(statement["valid_until"]) is int
                and statement["issued_at"]<=int(time())<statement["valid_until"])
        return raw,objects

    def _submit(self, kind, wire):
        txid=self.admission.grant(wire) if kind=="grant" else self.admission.payment(wire)
        return self.admission.status(txid)

    def handle(self, method, target, *, host, origin=None, media_type=None, body=b""):
        def response(code, raw=b"", mime="application/json", cache="no-store", csp=None):
            headers={"Content-Type":mime,"Cache-Control":cache,"X-Content-Type-Options":"nosniff",
                     "Referrer-Policy":"no-referrer","X-Frame-Options":"DENY"}
            if csp: headers["Content-Security-Policy"]=csp
            return code,headers,raw
        if host!=self.host or method not in {"GET","POST"} or type(target) is not str:
            return response(404)
        try:
            u=urlsplit(target)
            if u.netloc or u.scheme or u.fragment or not target.startswith("/") or "%" in u.path:
                return response(404)
            name=u.path[1:]
            if method=="GET" and not name and not u.query: name="index.html"
            if method=="POST":
                if (origin!=self.origin or media_type!="application/json" or u.query
                        or name not in {"operations/grant","operations/pay"}
                        or type(body) is not bytes or not 0<len(body)<=131072):
                    return response(404)
                try:
                    self._feed()
                except (ValueError,KeyError,TypeError,OverflowError,RecursionError,OSError):
                    return response(503)
                try:
                    kind="grant" if name.endswith("/grant") else "pay"
                    wire=canonical(json_input(body)) if kind=="grant" else body
                    return response(200,canonical(self._submit(kind,wire)))
                except (ValueError,KeyError,TypeError,OverflowError,RecursionError):
                    return response(409)
                except (OSError,TimeoutError):
                    return response(503)  # An ambiguous dispatch is not permission to retry.
            if name in self.assets and (not u.query or name.startswith("runtime/") and u.query=="sha256="+self.pins[name]):
                mime=("text/javascript" if name.endswith((".mjs",".js")) else "text/html"
                      if name.endswith(".html") else "application/wasm" if name.endswith(".wasm")
                      else "application/octet-stream")
                return response(200,self.assets[name],mime,csp=BLOB_CSP if name in {"verify.js","local.mjs"} else None)
            if name=="feed/"+self.room and not u.query:
                return response(200,self._feed()[0])
            if name.startswith("ipfs/") and u.query=="format=raw" and CID.fullmatch(name[5:]):
                _, current=self._feed()
                key=name[5:]
                if key in current:
                    val=current[key]
                elif self.historical_cid is not None:
                    val=self.historical_cid(key)
                else:
                    return response(404)
                require(type(val) is bytes and raw_cid(val)==name[5:])
                return response(200,val,"application/octet-stream",cache="private, max-age=31536000, immutable")
            match=re.fullmatch(r"operations/status/([a-f0-9]{64})",name)
            if match and not u.query:
                return response(200,canonical(self.admission.status(match[1])))
            return response(404)
        except (ValueError,KeyError,TypeError,OverflowError,RecursionError,OSError):
            return response(404)


class CommunityVisitorApplication(PublicVisitorApplication):
    """The public process holds no signing callbacks, private inputs or vault."""
    def _binding(self, profile, admission, url):
        from community_public_relay import VisitorRelay
        from community_h5_policy import CHAIN, pin
        require(type(admission) is VisitorRelay and pin(profile["chain"])==CHAIN)
        require(profile["mode"]=="community-00001-public-h5-v1" and
                url.scheme=="https" and url.hostname and profile["origin"]=="https://"+url.hostname)
        # A window may use the exact operator-pinned public IPv4 TLS origin.
        # No per-request address selection, redirects or visitor address inputs.
        if re.fullmatch(r"[0-9.]+",url.hostname):
            from ipaddress import IPv4Address
            address=IPv4Address(url.hostname)
            require(str(address)==url.hostname and address.is_global and
                    not address.is_multicast and not address.is_reserved)
            return
        require(len(url.hostname)<=253 and "." in url.hostname and
                all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",s)
                    for s in url.hostname.split(".")))
        require(url.hostname.split(".")[-1].isalpha() and not url.hostname.endswith((".local",".localhost")))

    def _submit(self, kind, wire):
        # The public relay has already validated this exact response. A second
        # status call can be refused after dispatch. Clients still verify proof.
        return self.admission.submit(kind,wire)

    def handle(self, method, target, **kwargs):
        try:
            self.admission.check_window()
            require(type(target) is str and 0<len(target)<=2048 and target.isascii()
                    and all(32<ord(c)<127 for c in target) and not target.startswith("//"))
            result=super().handle(method,target,**kwargs)
            self.admission.check_window()
            return result
        except (ValueError,OSError,TimeoutError):
            return 503,{"Cache-Control":"no-store"},b""
