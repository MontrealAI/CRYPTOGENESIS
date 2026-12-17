"""Generate a review-only TEST source candidate. Never modify or load an installed service."""
from hashlib import sha256
from pathlib import Path
import sys

PINNED={
    '708b08f9a6dbdf78c6fd2eab8af5d3bcf7cad9284a097b32411ddc686f579626',
    '53dd94e62f7321e091fa08a7c29f3ce9f015b004faa2fd419ebabdf505d7e2f1'
}

HELPER="""
async def quorum_pulse(page, exchange, folder, tip, *, deadline=30, grace=60):
    # The deadline for intake is unchanged. Only wait for the original read.
    clock=asyncio.get_running_loop().time
    cutoff=clock()+deadline
    task=asyncio.create_task(page.evaluate("call(active,'ping_seat')"))
    try:
        done,_=await asyncio.wait({task},timeout=deadline)
        if done and clock()<cutoff:
            require(task.result()==[tip]*3,'Quorum unavailable or stale')
            return True
        if exchange is None:
            raise TimeoutError('Seat check expired')
        exchange.close()
        print('QUORUM-CHECK-LATE intake closed',flush=True)
        remaining=cutoff+grace-clock()
        if remaining<=0:
            raise TimeoutError("Controller missed drain window")
        done,_=await asyncio.wait({task},timeout=remaining)
        if not done or clock()>=cutoff+grace:
            raise TimeoutError('No confirmed boundary')
        require(task.result()==[tip]*3,'Late seat mismatch')
        require(not os.path.lexists(exchange.inbox) and not os.path.lexists(folder/'inbox'),
                'Unresolved offer after timeout')
        # Exit maintain without renewal, consumption or automatic rotation.
        # The normal drain, journal and native replay checks still have to pass.
        return False
    finally:
        if not task.done():
            task.cancel()
        await asyncio.gather(task,return_exceptions=True)


"""

OLD="""        tips=await asyncio.wait_for(page.evaluate("call(active,'ping_seat')"),30)
        require(tips==[tip]*3,'Quorum unavailable or stale')
"""
NEW="""        if not await quorum_pulse(page,exchange,folder,tip):
            return False
"""


def candidate(data):
    if sha256(data).hexdigest() not in PINNED:
        raise ValueError('Unrecognized service')
    text=data.decode()
    if text.count(OLD)!=1 or text.count('async def maintain(')!=1:
        raise ValueError('Unexpected call site')
    result=text.replace(OLD,NEW).replace('async def maintain(',HELPER+'async def maintain(')
    compile(result,'candidate.py','exec')
    return result.encode()


if __name__=='__main__':
    # stdout only. No install, no signer state, no process control.
    sys.stdout.buffer.write(candidate(Path(sys.argv[1]).read_bytes()))
