"""Pure R2 timing calculations for already authenticated records. Never grants power."""
from dataclasses import dataclass, replace


def natural(n):
    if type(n) is not int or n < 0:
        raise ValueError('expected nonnegative integer')
    return n


def full_days_after(*events):
    # Integer UTC epoch seconds. Exclude the day of the last required event.
    return (max(map(natural,events))//86400+15)*86400


@dataclass(frozen=True)
class Opportunity:
    height: int
    minimum_height: int
    elapsed_minimum: int
    elapsed: int = 0
    status: str = 'WAIT'

    @classmethod
    def ruling(cls,B,E,H,M,seconds,*,upheld,timely):
        for n in (B,E,H,M,seconds):
            natural(n)
        if B>E or H<B or not M or not seconds or type(upheld)!=bool or type(timely)!=bool:
            raise ValueError('invalid plan')
        return cls(H,H+max(M,E-B),seconds,status='WAIT' if upheld and timely else 'NO_EXTENSION')

    def observe(self,height,elapsed,*,legal_expired):
        # Consume every height, regardless of whether there is a claim.
        if self.status in ('LAST','EXPIRED','NO_EXTENSION'):
            return replace(self,status='EXPIRED')
        if legal_expired is True:
            return replace(self,status='EXPIRED')
        if self.status=='HOLD' or legal_expired is not False or type(height)!=int or height!=self.height+1 or (
                type(elapsed)!=int or elapsed<self.elapsed):
            # Require replay from the last good prefix with authenticated evidence.
            return replace(self,status='HOLD')
        last=height>=self.minimum_height and elapsed>=self.elapsed_minimum
        return replace(self,height=height,elapsed=elapsed,status='LAST' if last else 'OPEN')
