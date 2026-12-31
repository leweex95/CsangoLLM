// Self-authored artificial dates and mappings. Never evidence of actual word history.
export function fixture() {
  const sources=[{id:'demo',name:'Synthetic teaching fixture',url:'',attribution:'CsángóLLM',
    license:'Project authored fixture',redistribution_ref:'Synthetic demo; no corpus content'}];
  const items=[
    ['ház','dwelling',1100,'casă'],['víz','water',1050,'apă'],['út','road',1200,'drum'],
    ['könyv','book',1320,'carte'],['iskola','school',1450,'școală'],['óra','timepiece',1530,'ceas'],
    ['híd','bridge',1250,'pod'],['ablak','window',1370,'fereastră'],['asztal','table',1460,'masă'],
    ['kert','garden',1300,'grădină'],['város','town',1270,'oraș'],['levél','letter',1490,'scrisoare'],
    ['levél','leaf',1150,'frunză'],['telefon','telephone',1880,'telefon'],['vonat','train',1830,'tren'],
    ['orvos','physician',1420,'medic'],['egyetem','university',1560,'universitate'],
    ['repülő','aircraft',1910,'avion'],['számítógép','computer',1950,'calculator'],
    ['adatbázis','database',1970,'bază de date'],['képernyő','screen',1960,'ecran'],
    ['hálózat','network',1980,null],['űrállomás','space station',1970,null],
    ['minta','uncertain interval',null,'model'],['jel','open date',null,null]
  ];
  const entries=items.map(([lemma,sense,year,ro],i)=>{
    const common={source_id:'demo',locator:'Artificial row '+(i+1),review_ref:'Fixture only'};
    const date=year===null ? null : {date_type:'attestation',scope:'sense',lower:year,upper:year,
      qualifier:'exact',confidence:'high',origin:i%3?'unknown':'inherited',...common};
    if(i===5 && date){date.lower=1480;date.upper=1550;date.qualifier='range';date.confidence='medium';}
    const dates=date?[date]:[];
    if(i===23)dates.push({date_type:'estimate',scope:'sense',lower:1450,upper:1550,
      qualifier:'approximate',confidence:'low',origin:'unknown',...common});
    if(i===24)dates.push({date_type:'attestation',scope:'sense',lower:null,upper:1600,
      qualifier:'before',confidence:'medium',origin:'unknown',...common});
    return {id:'demo-'+i,lemma,sense,pos:'noun',domain:'fixture',inventory_source:'demo',dates,
      romanian:ro?[{form:ro,confidence:i===11?'low':'medium',evidence:'documented',...common}]:[],
      attested:i===0?[{form:'minta változat',settlement:'Fixture locality',...common}]:[],
      synthetic:i===5?[{form:'minta javaslat',romanian:ro,status:'proposed',...common}]:[]};
  });
  return {schema_version:1,mode:'fixture',inventory_scope:'25 artificial sense records; dates and mappings are invented for demonstration.',
    sources,entries};
}
