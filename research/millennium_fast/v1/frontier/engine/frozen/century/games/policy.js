/* Ordered, cost-minimal native-threshold committee sizing in a hypothetical
 * independent-controller population. Research only. No operational election.
 * Include this file before the simulation in the offline reader. */
function centuryPolicy(owners, stress = 0, mode = 'adaptive') {
  if (!Number.isSafeInteger(owners) || owners < 0 ||
      ![0, 1, 2].includes(stress) || !['adaptive','fixed49','all'].includes(mode))
    throw new RangeError('Invalid committee scenario');
  const draws = 1200, limit = 1e-6, eligible = owners, selection = mode;
  const shock = [0, 1e-10, 1e-6][stress];
  // One adversarial controller in a small founding pool. Other bad sets are
  // disjoint worst cases. All counts use exact integral population floors.
  const bad = Math.min(owners, Math.max(1, Math.floor(owners / 10)) +
          Math.floor(owners / 50) + (stress ? Math.floor(owners / 20) : 0));
  function record(n, p) {
    const risk = Math.min(1, draws * (shock + p));
    return {n, q:n ? Math.floor(2 * n / 3) + 1 : 0, risk, limit, draws, eligible,
            safe:n >= 4 && risk <= limit, selection};
  }
  if (owners < 4 || shock * draws > limit) return record(0, 1);
  const chosen = mode === 'all' ? owners : mode === 'fixed49' ? Math.min(49, owners) : 0;
  if (chosen === owners) return record(owners, bad >= Math.ceil(owners / 3) ? 1 : 0);
  // h is the exact-law point mass at k=ceil(n/3), calculated in binary64.
  // Multiply the ratio of adjacent terms rather than subtracting two CDFs.
  let h = 1, k = 0, b = 0;
  for (let n=1; n<=owners; ++n) {
    if (n % 3 === 1) {
      h *= (bad - k) / (owners - n + 1) * (n / (k+1));
      ++k;
    } else {
      h *= (owners - bad - b) / (owners - n + 1) * (n / (b+1));
      ++b;
    }
    if (n < 4 || (chosen ? n !== chosen : n % 3 !== 1)) continue;
    if (!chosen && h > limit / draws - shock) continue;
    let p=h, term=h;
    for (let j=k; j<Math.min(n,bad); ++j) {
      term *= (bad - j) / (j + 1) * (n - j) / (owners - bad - n + j + 1);
      p += term;
      if (!chosen && p > limit / draws - shock) break;
    }
    if (chosen || p <= limit / draws - shock) return record(n,p);
  }
  return record(0,1);
}
if (typeof module !== 'undefined' && module.exports) module.exports.centuryPolicy = centuryPolicy;
