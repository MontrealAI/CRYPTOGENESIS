"""Collect a short-lived IPv4 certificate receipt on the private H4 route.

Only call after the separate field decision and exact provider IP readback.
Uses default TLS trust and hostname/IP verification (no flag to bypass it).
This is not a physical Safari check, public-opening check or write action.
"""
import hashlib
import hmac
import http.client
import ipaddress
import re
import socket
import ssl
import time


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def exact_ip(value):
    ip=ipaddress.IPv4Address(value)
    need(type(value) is str and str(ip)==value and ip.is_global and not ip.is_multicast,
         'current authenticated public IPv4 required')
    return str(ip)


def cert_fields(decoded, der, ip, now, stop):
    """Interpret only the peer certificate from a verified TLS connection."""
    need(type(now) is type(stop) is int and now<stop,'STOP already elapsed')
    entries={v for kind,v in decoded['subjectAltName'] if kind=='IP Address'}
    need(ip in entries and der,'certificate does not cover the observed IP')
    start=ssl.cert_time_to_seconds(decoded['notBefore'])
    end=ssl.cert_time_to_seconds(decoded['notAfter'])
    need(start<=now<stop<=end,'certificate does not cover the authorized window')
    return dict(ip_san=ip,not_before=start,not_after=end,
                fingerprint_sha256=hashlib.sha256(der).hexdigest())


def collect_certificate(provider_ip, now, stop):
    """Connect read-only to the exact authorized gateway, never a redirect."""
    ip=exact_ip(provider_ip)
    need(type(now) is type(stop) is int and now<stop,'STOP already elapsed')
    ctx=ssl.create_default_context(purpose=ssl.Purpose.SERVER_AUTH)
    need(ctx.check_hostname and ctx.verify_mode==ssl.CERT_REQUIRED,
         'unexpected local default TLS trust mode')
    # Finite timeout for the single handshake, not a limit on participant use.
    with socket.create_connection((ip,443),timeout=min(10,stop-now)) as raw:
        with ctx.wrap_socket(raw,server_hostname=ip) as tls:
            need(tls.getpeername()[0]==ip,'unexpected connected IP')
            f=cert_fields(tls.getpeercert(),tls.getpeercert(binary_form=True),ip,now,stop)
    return {'origin':'https://'+ip,'peer_sha256':f.pop('fingerprint_sha256'),
            'certificate':{'verified_system_trust':True,**f}}

# A certificate on disk and a listener are separate facts. Run the guest
# loopback check first, then the Mac public-origin check from the exact /32
# that will receive the gateway ingress rule. Never widen a rule to debug it.
def _challenge_request(ip, peer, token, now, stop):
    ctx=ssl.create_default_context(purpose=ssl.Purpose.SERVER_AUTH)
    need(ctx.check_hostname and ctx.verify_mode==ssl.CERT_REQUIRED,
         'unexpected default TLS trust')
    remaining=min(8,stop-time.time())
    need(remaining>0,'STOP already elapsed')
    try:
        raw=socket.create_connection((peer,443),timeout=remaining)
    except TimeoutError:
        return {'stage':'tcp-timeout'}
    except OSError:
        return {'stage':'tcp-connect'}
    with raw:
        try:
            secure=ctx.wrap_socket(raw,server_hostname=ip)
        except ssl.SSLCertVerificationError:
            return {'stage':'certificate-trust'}
        except (ssl.SSLError,TimeoutError,OSError):
            return {'stage':'tls-handshake'}
        with secure:
            need(secure.getpeername()[0]==peer,'unexpected socket peer')
            try:
                f=cert_fields(secure.getpeercert(),secure.getpeercert(binary_form=True),ip,now,stop)
            except (KeyError,TypeError,ValueError):
                return {'stage':'certificate-ip-or-expiry'}
            req=['GET /ready HTTP/1.1','Host: '+ip,'Connection: close']
            if token is not None:req.append('Authorization: Bearer '+token)
            try:
                left=min(8,stop-time.time())
                if left<=0:return {'stage':'stop-elapsed'}
                secure.settimeout(left)
                secure.sendall(('\r\n'.join(req)+'\r\n\r\n').encode('ascii'))
                with http.client.HTTPResponse(secure) as response:
                    response.begin()
                    left=min(8,stop-time.time())
                    if left<=0:return {'stage':'stop-elapsed'}
                    secure.settimeout(left)
                    body=response.read(129)
                    if time.time()>=stop:return {'stage':'stop-elapsed'}
                    return {'stage':'http','status':response.status,'body':body,
                            'peer_sha256':f['fingerprint_sha256']}
            except (http.client.HTTPException,OSError):
                return {'stage':'http-response'}


def qualify_private_probe(provider_ip, vantage, token, acknowledgement, now, stop):
    """Fixed non-wallet readiness probe. Returns redacted stage and verdict only.

    For vantage guest-loopback the caller must be the pinned gateway process.
    Both connections retain default host/IP certificate verification against
    provider_ip even when TCP is deliberately directed to its local listener.
    """
    ip=exact_ip(provider_ip)
    need(vantage in ('guest-loopback','external-exact-ip'),'unexpected probe vantage')
    need(type(now) is type(stop) is int and now<stop,'STOP already elapsed')
    need(type(token) is str and re.fullmatch(r'[a-f0-9]{64}',token)
         and type(acknowledgement) is bytes and 0<len(acknowledgement)<=128,
         'invalid protected readiness challenge')
    peer='127.0.0.1' if vantage=='guest-loopback' else ip
    good=_challenge_request(ip,peer,token,now,stop)
    if good['stage']!='http':
        return {'vantage':vantage,'qualified':False,'stage':good['stage'],'check':'authenticated'}
    if good['status']!=200 or not hmac.compare_digest(good['body'],acknowledgement):
        return {'vantage':vantage,'qualified':False,'stage':'http-unexpected','check':'authenticated',
                'status':good['status']}
    denied=_challenge_request(ip,peer,None,now,stop)
    if denied['stage']!='http':
        return {'vantage':vantage,'qualified':False,'stage':denied['stage'],'check':'uncredentialed'}
    if denied['peer_sha256']!=good['peer_sha256']:
        return {'vantage':vantage,'qualified':False,'stage':'certificate-changed','check':'uncredentialed'}
    if denied['status']!=403 or denied['body']:
        return {'vantage':vantage,'qualified':False,'stage':'http-unexpected','check':'uncredentialed',
                'status':denied['status']}
    return {'vantage':vantage,'qualified':True,'stage':'passed','peer_sha256':good['peer_sha256']}


def compare_private_probes(loopback, external):
    """Only trustworthy matching gateway and external packets close this gate."""
    need(loopback.get('vantage')=='guest-loopback' and external.get('vantage')=='external-exact-ip',
         'missing distinct independent probe locations')
    if loopback.get('qualified') is not True:
        return {'qualified':False,'boundary':'listener-or-local-tls','stage':loopback['stage']}
    if external.get('qualified') is not True:
        return {'qualified':False,'boundary':'external-reachability','stage':external['stage']}
    p=loopback.get('peer_sha256')
    need(type(p) is str and re.fullmatch(r'[a-f0-9]{64}',p),'missing verified certificate fingerprint')
    if p!=external.get('peer_sha256'):
        return {'qualified':False,'boundary':'external-reachability','stage':'certificate-changed'}
    return {'qualified':True,'boundary':'matching-private-readiness','stage':'passed'}
