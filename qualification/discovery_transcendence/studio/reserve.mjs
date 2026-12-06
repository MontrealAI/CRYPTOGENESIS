const limit = (1n << 63n) - 1n;
const whole = /^(0|[1-9][0-9]{0,18})$/;

function amount(text) {
  if (!whole.test(text)) throw new RangeError("FORMAT");
  const value = BigInt(text);
  if (value > limit) throw new RangeError("OVERFLOW");
  return value;
}

export function forecast(opening, schedule) {
  if (opening.length > 19 || schedule.length > 2624) throw new RangeError("LENGTH");
  const lines = schedule.trim().split(/\r?\n/);
  if (lines.length > 64) throw new RangeError("LENGTH");
  const periods = lines.map(line => {
    const inputs = line.trim().split(/[ \t]+/);
    if (inputs.length !== 2) throw new RangeError("FORMAT");
    return inputs.map(amount);
  });
  let cash = amount(opening);
  let funded = 0;
  const rows = [];
  for (const [inflow, maximum] of periods) {
    cash += inflow;
    if (cash > limit) throw new RangeError("OVERFLOW");
    const covered = cash >= maximum;
    rows.push({ available: cash, maximum, covered });
    if (!covered) break;
    cash -= maximum;
    funded += 1;
  }
  return { funded, total: periods.length, rows };
}
