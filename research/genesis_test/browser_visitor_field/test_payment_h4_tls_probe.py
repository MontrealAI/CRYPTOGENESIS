from unittest.mock import patch
import ssl
import payment_h4_tls_probe as p

CERT={'subjectAltName':[('IP Address','1.1.1.1')],
      'notBefore':'Jan  1 00:00:00 2026 GMT','notAfter':'Jan  7 00:00:00 2026 GMT'}
NOW=ssl.cert_time_to_seconds('Jan  2 00:00:00 2026 GMT')
class Sock:
    def __enter__(self):return self
    def __exit__(self,*a):return False
    def getpeername(self):return ('1.1.1.1',443)
    def getpeercert(self,binary_form=False):return b'disposable DER stand-in' if binary_form else CERT
class Trust:
    check_hostname=True
    verify_mode=ssl.CERT_REQUIRED
    def wrap_socket(self,sock,server_hostname=None):
        assert server_hostname=='1.1.1.1'
        return sock

def refuse(fn):
    try:fn()
    except (ValueError,ssl.SSLError):return
    raise AssertionError('unsafe TLS receipt accepted')

with patch.object(p.socket,'create_connection',return_value=Sock()) as connect:
    with patch.object(p.ssl,'create_default_context',return_value=Trust()) as context:
        got=p.collect_certificate('1.1.1.1',NOW,NOW+60)
        assert got['origin']=='https://1.1.1.1' and got['certificate']['verified_system_trust']
        connect.assert_called_once_with(('1.1.1.1',443),timeout=10)
        context.assert_called_once_with(purpose=ssl.Purpose.SERVER_AUTH)
        refuse(lambda:p.collect_certificate('10.0.0.1',NOW,NOW+60))
        refuse(lambda:p.collect_certificate('1.1.1.1',NOW,NOW))
        refuse(lambda:p.collect_certificate('1.1.1.1',NOW,NOW+7*86400))
        refuse(lambda:p.cert_fields(CERT,b'fixture','1.1.1.2',NOW,NOW+60))
    with patch.object(p.ssl,'create_default_context') as context:
        context.return_value.check_hostname=False
        refuse(lambda:p.collect_certificate('1.1.1.1',NOW,NOW+60))
    with patch.object(Trust,'wrap_socket',side_effect=ssl.SSLCertVerificationError), \
         patch.object(p.ssl,'create_default_context',return_value=Trust()):
        refuse(lambda:p.collect_certificate('1.1.1.1',NOW,NOW+60))
print('PASS: mandatory TLS trust, exact IP SAN, expiry and six refusals (mock network)')
