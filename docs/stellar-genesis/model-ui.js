'use strict';
const language = document.documentElement.lang;
const fr = language === 'fr';
const translate = (en, french) => fr ? french : en;
const form = document.querySelector('#scenario');
const data = JSON.parse(document.querySelector('#cases').textContent);
const locale = fr ? 'fr-CA' : 'en-CA';
const format = value => new Intl.NumberFormat(locale, {maximumSignificantDigits: 4, notation: value >= 1e8 || (value > 0 && value < 0.001) ? 'scientific' : 'standard'}).format(value);
const durations = seconds => {
  const [scale, unit] = seconds >= 31557600 ? [31557600, translate('years', 'ans')] : seconds >= 86400 ? [86400, translate('days', 'j')] : seconds >= 3600 ? [3600, 'h'] : seconds >= 60 ? [60, 'min'] : [1, 's'];
  return format(seconds / scale) + ' ' + unit;
};
const deliver = (key, value) => { document.getElementById(key).textContent = value; };
const names = ['participant_count','active_percent','events_per_active_participant_day','cross_domain_percent','wire_bytes_per_cross_round','link_megabit_per_second','contact_percent','path_distance','distance_unit','outage_hours'];
// Exact decimal arithmetic keeps a fully filled last message from claiming a second slot.
function decimalRatio(literal) {
  const [digits, exponent = '0'] = literal.trim().toLowerCase().split('e');
  const [whole, decimals = ''] = digits.split('.');
  const numerator = BigInt(whole + decimals);
  if (numerator === 0n) return [0n,1n];
  const shift = Number(exponent) - decimals.length;
  return shift >= 0 ? [numerator * 10n ** BigInt(shift),1n] : [numerator,10n ** BigInt(-shift)];
}
function multiplyRatios(...values) {
  return values.reduce(([a,b],[c,d])=>[a*c,b*d],[1n,1n]);
}
function approximate([a,b]) {
  if (a === 0n) return 0;
  const n=a.toString(), d=b.toString();
  const mantissa = digits => Number(digits.slice(0,16)) / 10**(Math.min(digits.length,16)-1);
  return (mantissa(n)/mantissa(d)) * 10**(n.length-d.length);
}
function render() {
  const fields = new FormData(form);
  const read = key => Number(fields.get(key));
  const decimal = /^(?:[0-9]+(?:[.][0-9]*)?|[.][0-9]+)(?:[eE][+-]?[0-9]+)?$/;
  const valid = names.filter(name => name !== 'distance_unit').every(name => {
    const literal = fields.get(name).trim();
    const value = read(name);
    return literal.length <= 96 && decimal.test(literal) && Number.isFinite(value)
      && (value === 0 ? !/[1-9]/.test(literal.split(/[eE]/)[0]) : value >= 1e-30 && value <= 1e30);
  });
  const wholeCounts = valid && ['participant_count', 'wire_bytes_per_cross_round'].every(name => {
    const [numerator, denominator] = decimalRatio(fields.get(name));
    return numerator > 0n && numerator % denominator === 0n;
  });
  const rates = ['active_percent','cross_domain_percent','contact_percent'];
  if (!valid || !wholeCounts || !rates.every(n => read(n) <= 100) || read('link_megabit_per_second') <= 0 || read('wire_bytes_per_cross_round') <= 0 || read('participant_count') <= 0) {
    deliver('message', translate('Enter nonnegative decimals. Nonzero inputs range from 1e−30 to 1e30. Use positive whole participant and byte counts, a positive link rate, and percentages from 0 to 100.', 'Saisir des décimaux positifs ou nuls. Les valeurs non nulles vont de 1e−30 à 1e30. Les participants et les octets sont des entiers positifs. Le débit est positif et les pourcentages vont de 0 à 100.'));
    ['demand','flight','queue','drain','load'].forEach(key => deliver(key, '—')); return;
  }
  deliver('message','');
  const exact = key => decimalRatio(fields.get(key));
  const demandRate = multiplyRatios(exact('participant_count'), exact('active_percent'), exact('events_per_active_participant_day'), [1n,8640000n]);
  const crossRate = multiplyRatios(demandRate, exact('cross_domain_percent'), [1n,100n]);
  const incomingRate = multiplyRatios(crossRate, exact('wire_bytes_per_cross_round'));
  const serviceRate = multiplyRatios(exact('link_megabit_per_second'), exact('contact_percent'), [1250n,1n]);
  const [roundN,roundD] = multiplyRatios(crossRate, exact('outage_hours'), [3600n,1n]);
  const [wireN,wireD] = exact('wire_bytes_per_cross_round');
  const queuedBytes = ((roundN + roundD - 1n) / roundD) * (wireN / wireD);
  const surplus = serviceRate[0]*incomingRate[1] - incomingRate[0]*serviceRate[1];
  const drain = surplus > 0n ? approximate(multiplyRatios([roundN,roundD], [wireN,wireD], [serviceRate[1]*incomingRate[1],surplus])) : Infinity;
  const demand = approximate(demandRate), incoming = approximate(incomingRate), service = approximate(serviceRate);
  const wire = read('wire_bytes_per_cross_round');
  const distance = read('path_distance') * {km:1000,au:149597870700,ly:299792458*31557600}[fields.get('distance_unit')];
  const roundTrip = 2*distance/299792458 + wire/(read('link_megabit_per_second')*125000);
  deliver('demand', format(demand) + ' ' + translate('events/s','opérations/s'));
  deliver('flight',durations(roundTrip));
  deliver('queue', format(Number(queuedBytes)) + ' ' + translate('bytes','octets'));
  deliver('load',format(incoming) + ' / ' + format(service) + ' ' + translate('bytes/s','octets/s'));
  deliver('drain', roundN === 0n ? durations(0) : surplus <= 0n ? translate('No finite drain time','Aucun rattrapage fini') : Number.isFinite(drain) ? durations(drain) : translate('Beyond display range','Hors plage d’affichage'));
}
function choose() {
  const record=data.find(c=>c.horizon===form.elements.horizon.value && c.case===form.elements.preset.value);
  for(const name of names) form.elements[name].value=record.inputs[name];
  render();
}
function thermal() {
  const exponent=Number(document.querySelector('#fraction').value), temperature=Number(document.querySelector('#temperature').value);
  const power=3.828e26 * 10**exponent * .3;
  const area=power/(.9*5.670374419e-8*(temperature**4 - 3**4));
  deliver('fraction-value', '10^'+exponent);
  deliver('watts',format(power)+' W');deliver('area',format(area)+' m²');
}
form.addEventListener('input',event=>{if(['horizon','preset'].includes(event.target.name))choose();else render();});
form.addEventListener('submit',event=>event.preventDefault());
document.querySelector('#restore').addEventListener('click',choose);
document.querySelector('#fraction').addEventListener('input',thermal);
document.querySelector('#temperature').addEventListener('change',thermal);
choose();thermal();
