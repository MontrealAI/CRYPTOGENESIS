"""Serialize the declared fixture framing and physical response over a real local byte stream."""
import hashlib
import socket
from threading import Thread
from .common import canonical,digest,require


def exchange(order, provider_digest, body, framing):
    metadata=canonical({'schema':'sovereign.civilization.local-range-frame.v1','request':order,'source_sha256':provider_digest,'response_sha256':digest(body)})
    header=(b'R01\0'+hashlib.shake_256(metadata).digest(max(0,framing-4)))[:framing]
    expected=framing+len(body)
    sender,receiver=socket.socketpair(socket.AF_UNIX,socket.SOCK_STREAM)
    faults=[]
    def write():
        try:
            sender.sendall(header);sender.sendall(body);sender.shutdown(socket.SHUT_WR)
        except OSError as exc:faults.append(str(exc))
    try:
        thread=Thread(target=write);thread.start();received=bytearray()
        while True:
            part=receiver.recv(65536)
            if not part:break
            received.extend(part);require(len(received)<=expected,'frame exceeded declared app wire length')
        thread.join();require(not faults and len(received)==expected and received[:framing]==header and received[framing:]==body,'local stream changed or truncated')
    finally:sender.close();receiver.close()
    return bytes(received[framing:]),{'billed_application_frame_bytes':expected,'actually_received_stream_bytes':len(received),'header_sha256':digest(header),'complete_frame_sha256':digest(received),'transport':'two endpoints of a real AF_UNIX stream on one machine; network-layer framing and international links unmeasured'}
