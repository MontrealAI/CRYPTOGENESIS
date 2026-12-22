"""Strict transport runner for the single-approved private H4 field lifecycle.

Only the two already scoped command builders can select subprocess argv.
Merely importing or inspecting this module never launches a process.
"""
import os
import select
import subprocess
import time

from pending_remote import Frames
from payment_h4_active_delivery import claim_active_source_argv
from payment_h4_observed_sideband import claim_observed_argv
from payment_h4_controller import need


def _deadline(stop):
    # Both clocks independently end the same approved operating window.
    now=time.time()
    need(type(stop) is int and now<stop,"approved provider window has elapsed")
    mono_stop=time.monotonic()+stop-now
    def left():
        remaining=min(stop-time.time(),mono_stop-time.monotonic())
        need(remaining>0,"approved provider window has elapsed")
        return remaining
    return left


def _transfer(fd,data,left):
    os.set_blocking(fd,False)
    pending=memoryview(data)
    while pending:
        _,w,_=select.select([], [fd], [], left())
        need(bool(w),"private provider write not confirmed")
        try:
            n=os.write(fd,pending[:65536])
        except BlockingIOError:
            continue
        need(n>0,"private provider transport ended")
        pending=pending[n:]


def _read_exact(fd,expected,left):
    # Never read ahead into the first native frame.
    os.set_blocking(fd,False)
    buf=bytearray()
    while len(buf)<len(expected):
        r,_,_=select.select([fd], [], [], left())
        need(bool(r),"private provider marker not confirmed")
        try:
            piece=os.read(fd,len(expected)-len(buf))
        except BlockingIOError:
            continue
        need(bool(piece),"private provider transport ended")
        buf.extend(piece)
        need(expected.startswith(buf),"unexpected private provider marker")


def _stopped(process,left):
    # Successful guest Close and zero SSH exit are needed independently.
    try:
        result=process.wait(timeout=left())
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("private provider channel exit unconfirmed") from exc
    need(result==0,"private provider channel exit unconfirmed")


def _abort(process):
    # Close local transports only. The independent provider STOP, not a
    # forced remote unmount or a second send, resolves ambiguity.
    for stream in (process.stdin,process.stdout):
        if stream is not None:
            stream.close()
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=1)


def open_claimed_active_stream(private_claims, **inputs):
    plan=inputs["plan"]
    packet=inputs["packet"]
    stop=plan["stop"]["at"]
    left=_deadline(stop)
    argv=claim_active_source_argv(private_claims,**inputs)
    from payment_h4_active_delivery import active
    _,cfg=active(packet["wire"],packet["wire_pin"],packet["bootstrap_pin"],packet["run"],
                 packet["seat"],packet["decision"],packet["scope"],packet["barrier_pin"])
    left()
    process=subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL,bufsize=0,start_new_session=True)
    try:
        _transfer(process.stdin.fileno(),packet["wire"],left)
        _read_exact(process.stdout.fileno(),
                    b"H4 INPUTS STAGED "+packet["wire_pin"].encode("ascii")+b"\n",left)
        frames=Frames(process.stdout.fileno(),process.stdin.fileno(),
                      max_frame=cfg["guest_config"]["frame_bytes"],stop=stop)
    except BaseException:
        _abort(process)
        raise
    closed=False
    def disconnect():
        nonlocal closed
        need(not closed,"private channel close cannot be repeated")
        closed=True
        try:
            process.stdin.close()
            _stopped(process,left)
        finally:
            _abort(process)
    return frames,disconnect


def send_claimed_observation(private_claims, **inputs):
    left=_deadline(inputs["plan"]["stop"]["at"])
    argv,marker,pin=claim_observed_argv(private_claims,**inputs)
    left()
    process=subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL,bufsize=0,start_new_session=True)
    expect=b"H4 OBSERVATION STAGED "+pin.encode("ascii")+b"\n"
    try:
        _transfer(process.stdin.fileno(),marker,left)
        process.stdin.close()
        _read_exact(process.stdout.fileno(),expect,left)
        _stopped(process,left)
        need(os.read(process.stdout.fileno(),1)==b"","unexpected provider sideband output")
        return expect[:-1].decode("ascii")
    finally:
        _abort(process)
