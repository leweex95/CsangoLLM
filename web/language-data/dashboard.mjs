export const STATUS = {
  one: 'Documented 1:1', many: 'Documented 1:N',
  synthetic: 'Synthetic only', unmapped: 'No released match'
};
export const normalize = s => String(s ?? '').normalize('NFC').toLocaleLowerCase('hu')
  .trim();
export const domainName = s => ({
  computing:'Computing',internet_ai:'Internet & AI',healthcare:'Healthcare',
  education:'Education',employment:'Employment',public_services:'Public services',
  transport:'Transport',household_urban:'Household & urban',general:'General'
})[s] ?? s;

export function distinctForms(entry) {
  // Accent distinctions matter; identical form + different locality is not another pronunciation.
  return [...new Set(entry.attested.map(x => normalize(x.form)))];
}
export function status(entry) {
  const count = distinctForms(entry).length;
  return count > 1 ? 'many' : count === 1 ? 'one' : entry.synthetic.length ? 'synthetic' : 'unmapped';
}
export function dateLabel(date) {
  const {lower,upper,qualifier} = date;
  return qualifier === 'before' ? 'Before '+upper :
    qualifier === 'after' ? 'After '+lower :
    qualifier === 'approximate' ? 'c. '+lower+(lower!==upper?'–'+upper:'') :
    lower===upper ? String(lower) : lower+'–'+upper;
}
export function timelineBucket(entry) {
  // Only definite sense-level attestation dates, not estimates or historical headword dates.
  const dates = entry.dates.filter(x => x.date_type==='attestation' && x.scope==='sense' &&
    x.lower!==null && x.upper!==null && x.lower>0 && x.qualifier!=='approximate' &&
    Math.ceil(x.lower/100)===Math.ceil(x.upper/100));
  if (!dates.length) return 'Unknown / imprecise';
  dates.sort((a,b)=>a.lower-b.lower);
  return String(Math.ceil(dates[0].lower/100))+'c';
}
export function metrics(entries) {
  const counts={one:0,many:0,synthetic:0,unmapped:0};
  const timeline = Object.create(null);
  const villages = Object.create(null);
  let dated=0, proposals=0;
  for (const e of entries) {
    counts[status(e)]++;
    if (e.dates.length) dated++;
    if (e.synthetic.length) proposals++;
    const bucket = timelineBucket(e);
    timeline[bucket]=(timeline[bucket]??0)+1;
    for(const village of new Set(e.attested.map(a=>a.settlement))) {
      villages[village]=(villages[village]??0)+1;
    }
  }
  return {counts,dated,proposals,headwords:new Set(entries.map(e=>normalize(e.lemma))).size,timeline,villages};
}
export function filterEntries(entries, filters) {
  const q=normalize(filters.query);
  return entries.filter(e=>{
    if(filters.status && status(e)!==filters.status)return false;
    if(filters.domain && e.domain!==filters.domain)return false;
    if(filters.date==='known' && !e.dates.length)return false;
    if(filters.date==='unknown' && e.dates.length)return false;
    if(filters.village && !e.attested.some(a=>a.settlement===filters.village))return false;
    return !q || [e.lemma,e.sense,...e.attested.map(a=>a.form),
      ...e.synthetic.flatMap(a=>[a.form,a.romanian])].some(s=>normalize(s).includes(q));
  });
}
