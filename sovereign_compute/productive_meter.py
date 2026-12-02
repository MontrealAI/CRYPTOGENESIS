"""Turn one complete civil day of sampled active power into exact quarter-hour energy totals."""
from csv import DictReader
from decimal import Decimal, InvalidOperation
from io import StringIO


def measure(content, date):
    reader = DictReader(StringIO(content.decode('ascii')), delimiter=';')
    if reader.fieldnames != ['Date','Time','Global_active_power']:
        raise ValueError('unexpected UCI meter columns')
    quarters = [0]*96
    count = 0
    for minute, row in enumerate(reader):
        clock = f'{minute//60:02}:{minute%60:02}:00'
        if minute >= 1440 or row.get('Date') != date or row.get('Time') != clock:
            raise ValueError('missing or out-of-order civil minute')
        try:
            watts = Decimal(row['Global_active_power'])*1000
            if not watts.is_finite() or watts < 0 or watts != watts.to_integral_value():
                raise ValueError('power must be a nonnegative whole number of watts')
        except (InvalidOperation,TypeError) as error:
            raise ValueError('missing or invalid active power') from error
        quarters[minute//15] += int(watts)
        count += 1
    if count != 1440:
        raise ValueError('incomplete civil day')
    return {'date':date,'minutes':count,'quarters_watt_minutes':quarters,'daily_watt_minutes':sum(quarters)}
