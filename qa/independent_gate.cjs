"use strict";
// Independent evidence gate. No VPP implementation imports; no network calls.
const CASES=[
  {
    "id": "DE01",
    "languages": [
      "de"
    ],
    "text": "Ich höre dich. Ach, das Buch liegt auf dem Tisch.",
    "tracks": [
      "lip"
    ],
    "min_ms": 6500,
    "focus": "ich/ach consonants, audible final consonants"
  },
  {
    "id": "DE02",
    "languages": [
      "de"
    ],
    "text": "Fünf müde Schüler mögen zwölf schöne Bücher.",
    "tracks": [
      "lip"
    ],
    "min_ms": 6500,
    "focus": "umlauts and vowel length"
  },
  {
    "id": "DE03",
    "languages": [
      "de"
    ],
    "text": "Ich möchte laufen. Ich habe mich verlaufen. Wir stehen wieder auf.",
    "tracks": [
      "lip"
    ],
    "min_ms": 8500,
    "focus": "word stress, prefix and separable verb"
  },
  {
    "id": "DE04",
    "languages": [
      "de"
    ],
    "text": "Der Hund spielt, die Katze springt, das Pferd läuft. Der Hund spielt, die Katze springt, das Pferd läuft.",
    "tracks": [
      "lip",
      "cue"
    ],
    "min_ms": 14000,
    "focus": "original educational song, articles and lyrics; each word highlight matches sung onset"
  },
  {
    "id": "EN01",
    "languages": [
      "en"
    ],
    "text": "Three thin threads. This is the other one. Please put both books back.",
    "tracks": [
      "lip"
    ],
    "min_ms": 8500,
    "focus": "British English target; voiced/unvoiced th, bilabial release"
  },
  {
    "id": "EN02",
    "languages": [
      "en"
    ],
    "text": "I want to record a record. Please present the present. We can begin again.",
    "tracks": [
      "lip"
    ],
    "min_ms": 8500,
    "focus": "contextual stress and connected speech"
  },
  {
    "id": "EN03",
    "languages": [
      "en"
    ],
    "text": "Please bring the blue bag. We will meet by the pool. Please bring the blue bag. We will meet by the pool. Please bring the blue bag. We will meet by the pool. Please bring the blue bag. We will meet by the pool. Please bring the blue bag. We will meet by the pool. Please bring the blue bag. We will meet by the pool.",
    "tracks": [
      "lip"
    ],
    "min_ms": 60000,
    "focus": "long-form drift, six repetitions at a natural pace with planned pauses; no time stretching"
  },
  {
    "id": "AR01",
    "languages": [
      "ar"
    ],
    "text": "هذا كتاب جديد. ذهب أحمد إلى المدرسة ثم عاد إلى البيت.",
    "tracks": [
      "lip"
    ],
    "min_ms": 8500,
    "focus": "Modern Standard Arabic, consonant distinctions"
  },
  {
    "id": "AR02",
    "languages": [
      "ar"
    ],
    "text": "قال المعلم: اقرأ السؤال، ثم اكتب الإجابة بوضوح. صبر الطفل وشكر معلمه.",
    "tracks": [
      "lip"
    ],
    "min_ms": 9000,
    "focus": "Modern Standard Arabic, emphatic and pharyngeal contrasts"
  },
  {
    "id": "AR03",
    "languages": [
      "ar"
    ],
    "text": "باب البيت مفتوح. ماما تحب التفاح. باب البيت مفتوح. ماما تحب التفاح.",
    "tracks": [
      "lip"
    ],
    "min_ms": 10000,
    "focus": "Arabic bilabial landmarks, repeated phrases"
  },
  {
    "id": "MX01",
    "languages": [
      "ar",
      "de"
    ],
    "text": "A (ar): اليوم نتعلم كلمة جديدة. B (de): Ich möchte ein Buch lesen. A (ar): أحسنتم، والآن نقرأ مرة أخرى. B (de): Ich möchte ein Buch lesen.",
    "tracks": [
      "lip"
    ],
    "min_ms": 13000,
    "focus": "two speakers, Arabic/German turn ownership and code-switching"
  },
  {
    "id": "MX02",
    "languages": [
      "ar",
      "en"
    ],
    "text": "A (ar): استمعوا إلى الجملة التالية. B (en): Please bring the blue bag. A (ar): أحسنتم، أعيدوا الجملة. B (en): Please bring the blue bag.",
    "tracks": [
      "lip"
    ],
    "min_ms": 13000,
    "focus": "two speakers, Arabic/English turn ownership"
  }
];
const CONTROLS=[
  [
    "C01",
    "DE01",
    "pass",
    null,
    "native positive control"
  ],
  [
    "C02",
    "DE01",
    "fail",
    "sync",
    "audio leads picture by 200 ms"
  ],
  [
    "C03",
    "DE01",
    "fail",
    "sync",
    "audio lags picture by 200 ms"
  ],
  [
    "C04",
    "EN03",
    "fail",
    "sync",
    "progressive drift (0 to 300 ms)"
  ],
  [
    "C05",
    "DE02",
    "fail",
    "pronunciation",
    "native recording with deliberate wrong target vowel"
  ],
  [
    "C06",
    "EN01",
    "fail",
    "text",
    "omit a required word"
  ],
  [
    "C07",
    "MX01",
    "fail",
    "speaker",
    "wrong speaker owns a turn"
  ],
  [
    "C08",
    "AR03",
    "fail",
    "audio",
    "silent or absent speech audio"
  ],
  [
    "C09",
    "DE04",
    "fail",
    "cue",
    "delay lyric highlight by 250 ms"
  ]
];
const RULES={
  "median_abs_ms": 60,
  "p95_abs_ms": 100,
  "max_abs_ms": 150,
  "drift_ms": 80,
  "max_uncertainty_ms": 40,
  "min_anchors": 6
};
const ISSUE_KINDS=[
  "pronunciation",
  "text",
  "speaker",
  "audio",
  "sync",
  "cue"
];
function matrix(){return [...CASES.flatMap(c=>[1,2,3].map(n=>({...c,case_id:`${c.id}-R${n}`,expected:"pass",control:false}))),...CONTROLS.map(([id,base,expected,axis,focus])=>({...CASES.find(c=>c.id===base),case_id:id,expected,axis,control:true,focus}))]}

function template(){return {version:2,vpp_commit:"",generator:"",generator_version:"",curator:"",run_manifest:"",rows:matrix().map(c=>({case_id:c.case_id,asset:"",sha256:"",run_id:"",reviewers:[1,2].map(()=>({id:"",qualified_languages:[],content_verified:false,track_verified:Object.fromEntries(c.tracks.map(t=>[t,false])),issues:[],anchors:Object.fromEntries(c.tracks.map(t=>[t,[]])),unobservable_reason:""}))}))}}

function median(a){const x=[...a].sort((a,b)=>a-b),n=x.length;return (x[Math.floor((n-1)/2)]+x[Math.floor(n/2)])/2}

function nonempty(x){return typeof x==="string"&&x.trim().length>0}

function number(x){return typeof x==="number"&&Number.isFinite(x)}

function anchorGate(anchors,duration){
  if(!Array.isArray(anchors)||anchors.length<RULES.min_anchors)return {complete:false,reason:"at least six landmarks required"};
  if(anchors.some(a=>!a||!nonempty(a.label)||![a.audio_ms,a.visual_ms,a.uncertainty_ms].every(number)||a.audio_ms<0||a.visual_ms<0||a.audio_ms>duration||a.visual_ms>duration||a.uncertainty_ms<0||a.uncertainty_ms>RULES.max_uncertainty_ms))return {complete:false,reason:"invalid, out-of-range, or ambiguous landmarks"};
  if(new Set(anchors.map(a=>a.visual_ms)).size!==anchors.length||new Set(anchors.map(a=>a.audio_ms)).size!==anchors.length)return {complete:false,reason:"duplicate landmark timestamps"};
  const buckets=[[],[],[]];for(const a of anchors)buckets[Math.min(2,Math.floor(a.visual_ms*3/duration))].push(a.audio_ms-a.visual_ms);
  if(buckets.some(b=>b.length<2))return {complete:false,reason:"two landmarks required in each duration third"};
  const signed=buckets.flat(),abs=signed.map(Math.abs).sort((a,b)=>a-b);
  const metrics={median_abs_ms:median(abs),p95_abs_ms:abs[Math.ceil(abs.length*.95)-1],max_abs_ms:abs.at(-1),drift_ms:Math.abs(median(buckets[2])-median(buckets[0])),signed_median_ms:median(signed),anchors:signed.length};
  const keys=["median_abs_ms","p95_abs_ms","max_abs_ms","drift_ms"];
  const failed=keys.some(k=>metrics[k]>RULES[k]);
  const upper=anchors.map(a=>Math.abs(a.audio_ms-a.visual_ms)+a.uncertainty_ms).sort((a,b)=>a-b);
  const maxUncertainty=anchors.reduce((m,a)=>Math.max(m,a.uncertainty_ms),0);
  const upper_bounds={median_abs_ms:median(upper),p95_abs_ms:upper[Math.ceil(upper.length*.95)-1],max_abs_ms:upper.at(-1),drift_ms:metrics.drift_ms+2*maxUncertainty};
  if(!failed&&keys.some(k=>upper_bounds[k]>RULES[k]))return {complete:false,reason:"uncertainty overlaps an acceptance limit",metrics,upper_bounds};
  return {complete:true,metrics,upper_bounds,failed};
}

function evaluateCase(c,row,verifyMedia){
  const problems=[],axes=new Set(),details=[];
  const incomplete=message=>problems.push(message);
  if(!row)return {case_id:c.case_id,decision:"REVIEW",complete:false,problems:["missing case"],axes:[]};
  if(!nonempty(row.run_id))incomplete("missing generation/control run ID");
  let media;
  try{media=verifyMedia(row);if(!media||!number(media.duration_ms)||media.duration_ms<=0||!media.has_video)throw Error("unusable video metadata");}
  catch(e){incomplete(`media evidence: ${e.message}`);return {case_id:c.case_id,decision:"REVIEW",complete:false,problems,axes:[]};}
  if(media.duration_ms<c.min_ms)axes.add("duration");
  if(!media.has_audio)axes.add("audio");
  const reviewers=row.reviewers;
  if(!Array.isArray(reviewers)||reviewers.length!==2||reviewers.some(r=>!r||!nonempty(r.id))||new Set(reviewers.map(r=>r.id.trim().toLowerCase())).size!==2){
    incomplete("two distinct independent reviewers required");
  }else for(const r of reviewers){
    const report={reviewer:r.id,tracks:{},issues:r.issues,observed_axes:[]};details.push(report);
    if(!Array.isArray(r.qualified_languages)||!c.languages.every(l=>r.qualified_languages.includes(l)))incomplete(`${r.id}: required language qualification missing`);
    if(r.content_verified!==true)incomplete(`${r.id}: full content review not completed`);
    let silent=false; const observed=new Set();
    if(!Array.isArray(r.issues)){incomplete(`${r.id}: issues must be an array`);}
    else for(const i of r.issues){
      if(!i||!ISSUE_KINDS.includes(i.kind)||!number(i.at_ms)||i.at_ms<0||i.at_ms>media.duration_ms||!nonempty(i.note)){incomplete(`${r.id}: invalid issue evidence`);continue;}
      if((i.kind==="cue"&&!c.tracks.includes("cue"))||(i.kind==="sync"&&!c.tracks.includes("lip"))){incomplete(`${r.id}: issue axis is not applicable`);continue;}
      axes.add(i.kind);observed.add(i.kind);if(i.kind==="audio"&&i.no_usable_speech===true)silent=true;
    }
    if(!media.has_audio||silent){
      if(!observed.has("audio")||!nonempty(r.unobservable_reason))incomplete(`${r.id}: missing independent audio-failure evidence or unobservable reason`);
      report.observed_axes=[...observed];continue;
    }
    for(const t of c.tracks){
      if(r.track_verified?.[t]!==true)incomplete(`${r.id}/${t}: full track review not completed`);
      const g=anchorGate(r.anchors?.[t],media.duration_ms);report.tracks[t]=g;
      if(!g.complete)incomplete(`${r.id}/${t}: ${g.reason}`);
      else if(g.failed){const axis=t==="lip"?"sync":"cue";axes.add(axis);observed.add(axis);}
    }
    report.observed_axes=[...observed];
  }
  const complete=problems.length===0;
  return {case_id:c.case_id,decision:axes.size?"FAIL":complete?"PASS":"REVIEW",complete,axes:[...axes],problems,media,details};
}

function evaluate(data,verifyMedia){
  const expected=matrix(),global=[];
  if(data?.version!==2||!["vpp_commit","generator","generator_version","curator","run_manifest"].every(k=>nonempty(data?.[k]))||!/^[0-9a-f]{40}$/i.test(data?.vpp_commit||""))global.push("missing run provenance or invalid commit SHA");
  const rows=Array.isArray(data?.rows)?data.rows:[];
  const byId=new Map(),hashes=new Set(),runs=new Set();
  for(const r of rows){
    if(!r||!expected.some(c=>c.case_id===r.case_id)||byId.has(r.case_id)){global.push("unexpected or duplicate case");continue;}
    byId.set(r.case_id,r);
    if(typeof r.sha256!=="string"||!/^[0-9a-f]{64}$/i.test(r.sha256)||hashes.has(r.sha256.toLowerCase()))global.push(`missing/duplicate asset hash: ${r.case_id}`);else hashes.add(r.sha256.toLowerCase());
    if(!nonempty(r.run_id)||runs.has(r.run_id))global.push(`missing/duplicate run ID: ${r.case_id}`);else runs.add(r.run_id);
    if(Array.isArray(r.reviewers)&&r.reviewers.some(v=>v&&nonempty(v.id)&&nonempty(data?.curator)&&v.id.trim().toLowerCase()===data.curator.trim().toLowerCase()))global.push(`curator cannot review: ${r.case_id}`);
  }
  const results=expected.map(c=>{const r=evaluateCase(c,byId.get(c.case_id),verifyMedia);return {...r,control:c.control,expected:c.expected,expected_axis:c.axis||null,accepted:r.complete&&(c.expected==="pass"?r.decision==="PASS":r.decision==="FAIL"&&r.axes.includes(c.axis)&&r.details?.length===2&&r.details.every(d=>d.observed_axes.includes(c.axis)))}});
  const accepted=results.filter(r=>r.accepted).length;
  return {decision:global.length===0&&accepted===expected.length?"PASS":"BLOCKED",rules:RULES,total:expected.length,accepted,global_problems:global,results,disclaimer:"Evidence gate only. Human annotations and media provenance must be independently audited; no automatic phoneme/lip-sync inference."};
}

function selfTest(){
  const assert=(b,s)=>{if(!b)throw Error(s)};
  const duration=9000;
  const make=(offset=0)=>[1000,2000,4000,5000,7000,8000].map((v,i)=>({label:`landmark-${i}`,visual_ms:v,audio_ms:v+offset,uncertainty_ms:20}));
  assert(anchorGate(make(),duration).complete&&!anchorGate(make(),duration).failed,"aligned");
  assert(anchorGate(make(-200),duration).failed,"lead");
  assert(anchorGate(make(200),duration).failed,"lag");
  const drift=make().map((a,i)=>({...a,audio_ms:a.audio_ms+[0,0,40,50,150,160][i]}));
  assert(anchorGate(drift,duration).failed,"drift");
  assert(!anchorGate(make().slice(0,5),duration).complete,"incomplete anchors");
  const c=matrix()[0],reviewer=id=>({id,qualified_languages:["de"],content_verified:true,track_verified:{lip:true},issues:[],anchors:{lip:make()},unobservable_reason:""});
  const row={run_id:"1",reviewers:[reviewer("a"),reviewer("b")]};
  const probe=()=>({duration_ms:duration,has_audio:true,has_video:true});
  assert(evaluateCase(c,row,probe).decision==="PASS","positive");
  row.reviewers[0].issues=[{kind:"pronunciation",at_ms:1000,note:"known incorrect target vowel"}];
  assert(evaluateCase(c,row,probe).decision==="FAIL","pronunciation");
  row.reviewers[0].issues=[];row.reviewers[1].id="a";
  assert(evaluateCase(c,row,probe).decision==="REVIEW","duplicate reviewer");
  const song={...c,tracks:["lip","cue"]};row.reviewers=[reviewer("a"),reviewer("b")];
  row.reviewers.forEach(r=>{r.anchors.cue=make(250);r.track_verified.cue=true;});
  assert(evaluateCase(song,row,probe).axes.includes("cue"),"cue offset");
  assert(evaluate(template(),probe).decision==="BLOCKED","empty evidence fail closed");
  assert(matrix().length===45,"case count");
  row.reviewers=[reviewer("a"),reviewer("b")];
  row.reviewers[0].issues=[{kind:"sync",at_ms:3000,note:"localized frozen mouth outside chosen landmarks"}];
  assert(evaluateCase(c,row,probe).decision==="FAIL","localized sync defect outside anchors");
  row.reviewers=[reviewer("a"),reviewer("b")];
  row.reviewers[0].track_verified.lip=false;
  assert(evaluateCase(c,row,probe).decision==="REVIEW","unchecked complete track");
  row.reviewers=[reviewer("a"),reviewer("b")];
  row.reviewers.forEach(r=>r.anchors.lip=make(55));
  assert(!evaluateCase(c,row,probe).complete,"uncertain threshold must not pass");
  const silentProbe=()=>({duration_ms:duration,has_audio:false,has_video:true});
  row.reviewers.forEach(r=>r.unobservable_reason="no stream");
  assert(!evaluateCase(c,row,silentProbe).complete,"missing stream requires independent audio issue");
  row.reviewers.forEach(r=>r.issues=[{kind:"audio",at_ms:0,note:"no speech track",no_usable_speech:true}]);
  assert(evaluateCase(c,row,silentProbe).complete&&evaluateCase(c,row,silentProbe).decision==="FAIL","verified missing audio");
  assert(evaluate({...template(),rows:[{case_id:c.case_id,sha256:42,reviewers:{some:"bad"}}]},probe).decision==="BLOCKED","malformed provenance");
  const report=evaluate(template(),probe);
  assert(report.accepted===0&&report.total===45,"no empty-evidence acceptance");
  return "18 independent gate logic assertions passed; no real media tested";
}

function cli(){
  const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto"),cp=require("node:child_process");
  const [mode,input,rootArg]=process.argv.slice(2);
  if(mode==="--self-test"){console.log(selfTest());return;}
  if(mode==="--template"){console.log(JSON.stringify(template(),null,2));return;}
  if(mode==="--cases"){console.log(JSON.stringify(matrix(),null,2));return;}
  if(mode!=="--evaluate"||!input||!rootArg){console.error("Usage: node independent_gate.cjs --cases | --template | --self-test | --evaluate evidence.json assets_directory");process.exitCode=2;return;}
  const root=fs.realpathSync(rootArg);
  const verifyMedia=row=>{
    if(!nonempty(row.asset)||path.isAbsolute(row.asset))throw Error("relative asset path required");
    const asset=fs.realpathSync(path.resolve(root,row.asset)),rel=path.relative(root,asset);
    if(!rel||rel===".."||rel.startsWith(`..${path.sep}`)||path.isAbsolute(rel))throw Error("asset outside approved directory");
    const stat=fs.statSync(asset);if(!stat.isFile()||stat.size<1||stat.size>512*1024*1024)throw Error("invalid asset or above 512 MiB");
    const sha=crypto.createHash("sha256").update(fs.readFileSync(asset)).digest("hex");
    if(sha!==row.sha256?.toLowerCase())throw Error("asset checksum mismatch");
    const p=cp.spawnSync("ffprobe",["-v","error","-protocol_whitelist","file,pipe","-show_streams","-show_format","-of","json","-i",asset],{encoding:"utf8",timeout:30000,maxBuffer:1024*1024});
    if(p.error||p.status!==0)throw Error("ffprobe unavailable or media cannot be probed");
    const j=JSON.parse(p.stdout),duration_ms=Number(j.format?.duration)*1000;
    return {duration_ms,has_audio:j.streams.some(s=>s.codec_type==="audio"),has_video:j.streams.some(s=>s.codec_type==="video"&&!s.disposition?.attached_pic)};
  };
  const result=evaluate(JSON.parse(fs.readFileSync(input,"utf8")),verifyMedia);
  console.log(JSON.stringify(result,null,2));
  process.exitCode=result.decision==="PASS"?0:1;
}

module.exports={matrix,template,anchorGate,evaluateCase,evaluate,selfTest};
if(require.main===module){try{cli();}catch(e){console.error(e.message);process.exitCode=2;}}
