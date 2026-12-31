// A cutoff is a scenario, never a measurement of dialect composition.
export const STATES = ['retained', 'substituted', 'missing', 'uncertain'];
export const LABELS = {retained:'Hungarian retained', substituted:'Romanian substituted',
  missing:'No qualifying Romanian equivalent', uncertain:'Chronologically uncertain'};
export const normalize = s => String(s ?? '').normalize('NFC').toLocaleLowerCase('hu').trim();
export const CURRENT_YEAR = new Date().getFullYear();
export const clampYear = (y, max=CURRENT_YEAR) => Math.max(900, Math.min(max, Math.round(y)));

export function dateLabel(d) {
  if (!d) return 'Unknown';
  if (d.qualifier === 'before') return 'Before ' + d.upper;
  if (d.qualifier === 'after') return 'After ' + d.lower;
  if (d.qualifier === 'approximate') return 'c. ' + d.lower + (d.upper === d.lower ? '' : '–' + d.upper);
  return d.lower === d.upper ? String(d.lower) : d.lower + '–' + d.upper;
}

// Open bounds are exclusive. Approximation has no defensible hard boundary.
export function bounds(d) {
  if (!d || d.scope !== 'sense' || !['attestation','estimate'].includes(d.date_type)) return null;
  const {lower:l, upper:u, qualifier:q} = d;
  if (q === 'exact' && Number.isInteger(l) && l === u) return [l,l];
  if (q === 'range' && Number.isInteger(l) && Number.isInteger(u) && l <= u) return [l,u];
  if (q === 'before' && l === null && Number.isInteger(u)) return [-Infinity,u-1];
  if (q === 'after' && Number.isInteger(l) && u === null) return [l+1,Infinity];
  return null;
}

export function firstDate(entry) {
  // Prefer sense attestations; headword dates are never transferred to a sense.
  const dates = (entry.dates ?? []).filter(d => d.scope === 'sense');
  const att = dates.filter(d => d.date_type === 'attestation');
  const chosen = att.length ? att : dates.filter(d => d.date_type === 'estimate');
  if (!chosen.length) {
    const head = (entry.dates ?? []).filter(d=>d.scope==='headword');
    const date = [...head].sort((a,b)=>(a.lower ?? -Infinity)-(b.lower ?? -Infinity))[0] ?? null;
    return {date, interval:null, confidence:'unknown'};
  }
  const ordered = [...chosen].sort((a,b) => (a.lower ?? -Infinity) - (b.lower ?? -Infinity));
  // An imprecise candidate can precede a precise one; do not erase uncertainty.
  const intervals = chosen.map(bounds);
  if (intervals.some(x => !x)) return {date:ordered[0], interval:null, confidence:'uncertain'};
  const interval = [Math.min(...intervals.map(x=>x[0])), Math.min(...intervals.map(x=>x[1]))];
  const confidence = chosen.some(d => !d.confidence || d.confidence === 'unknown')
    ? 'unknown' : chosen.some(d => d.confidence === 'low')
    ? 'low' : chosen.some(d => d.date_type === 'estimate' || d.confidence === 'medium' ||
      d.qualifier !== 'exact') ? 'medium' : 'high';
  return {date:ordered[0], interval, confidence};
}

export function hasRomanian(e) {
  return (e.romanian ?? []).some(r => r.evidence === 'documented' && ['high','medium'].includes(r.confidence));
}
export function classify(prepared, year) {
  const b = prepared.interval;
  if (!b || prepared.confidence === 'low' || ['uncertain','unknown'].includes(prepared.confidence)) return 'uncertain';
  if (b[1] <= year) return 'retained';
  if (b[0] > year) return prepared.translated ? 'substituted' : 'missing';
  return 'uncertain';
}
export function prepare(entries) {
  const ids = new Set();
  return entries.map(e => {
    if (!e.id || ids.has(e.id)) throw new Error('Missing or duplicate sense ID');
    ids.add(e.id);
    const d = firstDate(e);
    const search = normalize([e.lemma,e.sense,e.pos,...(e.romanian??[]).map(r=>r.form),
      ...(e.attested??[]).map(r=>r.form),...(e.synthetic??[]).map(r=>r.form)].join(' '));
    return {...e,...d,translated:hasRomanian(e), search};
  });
}
export function mappingStatus(e) {
  return (e.attested??[]).length ? 'documented' : (e.synthetic??[]).length ? 'synthetic' : 'unmapped';
}
export function filterEntries(entries, f={}) {
  const q = normalize(f.query);
  return entries.filter(e => {
    if (q && !e.search.includes(q)) return false;
    if (f.origin && (e.origin || 'unknown') !== f.origin && !(e.dates??[]).some(d => (d.origin || 'unknown') === f.origin)
      && !(f.origin === 'unknown' && !(e.dates??[]).length)) return false;
    if (f.source && e.inventory_source !== f.source &&
      !['dates','attested','synthetic','romanian'].some(k=>(e[k]??[]).some(r=>r.source_id===f.source))) return false;
    if (f.confidence && e.confidence !== f.confidence) return false;
    if (f.mapping && mappingStatus(e) !== f.mapping) return false;
    if (f.evidence === 'documented' && !(e.attested??[]).length) return false;
    if (f.evidence === 'synthetic' && !(e.synthetic??[]).length &&
      !(e.romanian??[]).some(r=>r.evidence==='synthetic')) return false;
    if (f.from || f.to) {
      if (!e.interval) return false;
      if (f.from && e.interval[1] < Number(f.from)) return false;
      if (f.to && e.interval[0] > Number(f.to)) return false;
    }
    if (f.state && classify(e,f.year) !== f.state) return false;
    return true;
  });
}

// Difference arrays: O(records + years), then O(1) counts per slider event.
export function distribution(entries, max=CURRENT_YEAR) {
  const n = max-900+1;
  const events = Object.fromEntries(STATES.map(k=>[k,new Float64Array(n+1)]));
  let unknownDates=0, noTranslation=0;
  function add(k,lo,hi) {
    lo=Math.max(900,lo); hi=Math.min(max,hi);
    if (lo>hi) return;
    events[k][lo-900]++; events[k][hi-900+1]--;
  }
  for (const e of entries) {
    if (!e.date || e.date.scope !== 'sense') unknownDates++;
    if (!e.translated) noTranslation++;
    const b=e.interval;
    if (!b || ['low','uncertain','unknown'].includes(e.confidence)) { add('uncertain',900,max); continue; }
    const [lo,hi]=b;
    add(e.translated?'substituted':'missing',900,lo-1);
    add('uncertain',lo,hi-1);
    add('retained',hi,max);
  }
  const years = Array.from({length:n},()=>({}));
  for (const k of STATES) {
    let count=0;
    for(let i=0;i<n;i++){count+=events[k][i]; years[i][k]=count;}
  }
  return {years, unknownDates, noTranslation, total:entries.length};
}
export function statsAt(dist, year) {
  const counts=dist.years[clampYear(year,900+dist.years.length-1)-900];
  const resolved=counts.retained+counts.substituted;
  return {...counts,resolved,total:dist.total,unknownDates:dist.unknownDates,noTranslation:dist.noTranslation,
    hungarianShare:resolved ? counts.retained/resolved : null};
}
export function sortEntries(entries, key='lemma', descending=false) {
  const collator=new Intl.Collator('hu',{numeric:true});
  const val=e=>key==='date' ? (e.interval?.[0] ?? Infinity) :
    key==='confidence' ? e.confidence : key==='sense' ? e.sense : e.lemma;
  return [...entries].sort((a,b)=>{
    const x=val(a),y=val(b);
    const cmp=typeof x==='number' && typeof y==='number' ? (x===y?0:x<y?-1:1) : collator.compare(x,y);
    return (descending?-cmp:cmp) || collator.compare(a.id,b.id);
  });
}
