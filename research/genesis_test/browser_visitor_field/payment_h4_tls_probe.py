"""Collect a short-lived IPv4 certificate receipt on the private H4 route.

Only call after the separate field decision and exact provider IP readback.
Uses default TLS trust and hostname/IP verification (no flag to bypass it).
This is not a physical Safari check, public-opening check or write action.
"""
import hashlib
import ipaddress
import socket
import ssl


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
