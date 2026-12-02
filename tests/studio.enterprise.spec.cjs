const {test,expect}=require("@playwright/test");
const fs=require("node:fs");
const path=require("node:path");
const os=require("node:os");
const crypto=require("node:crypto");
const folder=path.resolve("enterprise-results","evidence");
const origin="http://127.0.0.1:8765";
const srt="1\n00:00:00,100 --> 00:00:00,700\nEin Nomen\nاسم\n\n2\n00:00:00,800 --> 00:00:01,500\nein Verb\nفعل\n";
const media=path.join(__dirname,"enterprise.webm");
const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
function write(name,data){
  fs.mkdirSync(folder,{recursive:true});
  fs.writeFileSync(path.join(folder,name),JSON.stringify(data,null,2));
}
async function blockExternal(context,attempts){
  await context.route("**/*",async route=>{
    const url=new URL(route.request().url());
    if((url.protocol==="http:"||url.protocol==="https:")&&url.origin!==origin){
      attempts.push({url:url.href,method:route.request().method()});
      return route.abort();
    }
    return route.continue();
  });
}
async function inspect(page,name,summary){
  const results=await page.evaluate(async()=>window.axe.run(document,{
    runOnly:{type:"tag",values:["wcag2a","wcag2aa","wcag21a","wcag21aa","wcag22aa"]}
  }));
  write(name+".axe.json",results);
  fs.writeFileSync(path.join(folder,name+".aria.txt"),await page.locator("main").ariaSnapshot());
  await page.screenshot({path:path.join(folder,name+".png"),animations:"disabled"});
  summary.push({state:name,axeVersion:results.testEngine.version,
    violations:results.violations.map(r=>({id:r.id,impact:r.impact,nodes:r.nodes.length})),
    manualReview:results.incomplete.map(r=>({id:r.id,nodes:r.nodes.length})),
    automatedPassRules:results.passes.length});
  write("accessibility-summary.json",summary);
}

test("audit automated WCAG rules and local-only network behavior in eight UI states",async({page,context})=>{
  const attempts=[],errors=[],summary=[];
  await blockExternal(context,attempts);
  page.on("pageerror",e=>errors.push(e.message));
  await page.addInitScript({path:require.resolve("axe-core/axe.min.js")});
  for(const width of [390,1440]){
    await page.setViewportSize({width,height:900});
    await page.goto("/");
    await expect(page.locator("#status")).toBeVisible();
    await inspect(page,"director-initial-"+width,summary);
    await page.locator("details.advanced > summary").click();
    await page.locator("#promptInput").fill("Create a 10 second 16:9 video. No background music. Add subtle background music.");
    await page.locator("#analyzeBtn").click();
    await expect(page.locator("#status")).toContainText("REVIEW / FIX REQUIRED");
    await inspect(page,"director-review-"+width,summary);
    await page.goto("/quality-studio.html");
    await inspect(page,"quality-initial-"+width,summary);
    await page.locator("#videoFile").setInputFiles(media);
    await page.locator("#srtFile").setInputFiles({name:"fixture.srt",mimeType:"text/plain",buffer:Buffer.from(srt)});
    const report={stages:{acoustic_drift_1:{status:"completed",evidence:{
      audio_sha256:sha(fs.readFileSync(media)),reference_srt_sha256:sha(srt),
      model:"Synthetic enterprise UI fixture",
      cue_drift:[{cue:1,status:"drift_candidate",onset_error_ms:-200,acoustic_start_ms:300,acoustic_end_ms:600}],
      rows:[{cue:1,expected:"Ein",heard_candidate:"ein",start:.3,end:.4,status:"candidate_match"}]
    }}}};
    await page.locator("#reportFile").setInputFiles({name:"fixture.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(report))});
    await expect(page.locator("#status")).toContainText("1 source-bound");
    await expect(page.locator("#captionList button")).toHaveCount(2);
    await page.locator("#captionList button").first().click();
    await expect(page.locator("#saveTiming")).toBeEnabled();
    await expect(page.locator("#captionList")).toContainText("اسم");
    await expect.poll(()=>page.locator("#video").evaluate(v=>v.readyState>=2&&!v.seeking)).toBe(true);
    await inspect(page,"quality-review-"+width,summary);
  }
  write("local-network-and-errors.json",{externalRequests:attempts,browserErrors:errors});
  expect.soft(attempts,"No external HTTP requests during tested workflows").toEqual([]);
  expect.soft(errors,"No unhandled browser errors").toEqual([]);
  expect(summary.flatMap(r=>r.violations.map(v=>({state:r.state,...v}))),
    "Automated WCAG A/AA findings remain release blockers until reviewed").toEqual([]);
});

test("record cold local page-load baselines without claiming a production SLA",async({browser})=>{
  const samples=[],attempts=[],errors=[];
  for(const route of ["/","/quality-studio.html"]){
    for(let i=0;i<5;i++){
      const context=await browser.newContext({viewport:{width:1440,height:900},serviceWorkers:"block"});
      try{
        await blockExternal(context,attempts);
        const page=await context.newPage();
        page.on("pageerror",e=>errors.push(e.message));
        await page.goto(origin+route,{waitUntil:"load"});
        await expect(page.locator("main h1")).toBeVisible();
        const timing=await page.evaluate(()=>{
          const nav=performance.getEntriesByType("navigation")[0];
          const resources=performance.getEntriesByType("resource");
          const round=n=>Math.round(n*100)/100;
          return {
            domContentLoadedMs:round(nav.domContentLoadedEventEnd),
            loadMs:round(nav.loadEventEnd||performance.now()),
            encodedBytes:nav.encodedBodySize+resources.reduce((n,r)=>n+r.encodedBodySize,0),
            resourceCount:resources.length,
            resources:resources.map(r=>({path:new URL(r.name).pathname,encodedBytes:r.encodedBodySize}))
          };
        });
        samples.push({route,iteration:i+1,...timing});
      }finally{await context.close();}
    }
  }
  const median=values=>[...values].sort((a,b)=>a-b)[Math.floor(values.length/2)];
  write("performance-baseline.json",{environment:{platform:os.platform(),arch:os.arch(),browser:browser.version(),
    cpu:os.cpus()[0]?.model,cpus:os.cpus().length,ramBytes:os.totalmem()},
    scope:"Cold static UI over localhost; no inference, production network, real device or concurrency.",
    samples,summary:["/","/quality-studio.html"].map(route=>{
      const group=samples.filter(s=>s.route===route);
      return {route,medianLoadMs:median(group.map(s=>s.loadMs)),maxLoadMs:Math.max(...group.map(s=>s.loadMs)),
        medianEncodedBytes:median(group.map(s=>s.encodedBytes))};
    }),externalRequests:attempts,browserErrors:errors});
  expect(samples).toHaveLength(10);
  expect(attempts).toEqual([]);
  expect(errors).toEqual([]);
});
