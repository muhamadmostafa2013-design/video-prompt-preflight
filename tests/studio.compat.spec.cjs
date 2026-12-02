const {test,expect}=require("@playwright/test");
const fs=require("node:fs");
const path=require("node:path");
const crypto=require("node:crypto");
const folder=path.resolve("compat-results","evidence");
const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
const srt="1\n00:00:00,100 --> 00:00:00,700\nEin Nomen\nاسم\n\n2\n00:00:00,800 --> 00:00:01,500\nEin Verb\nفعل\n";
function output(name,data){
  fs.mkdirSync(folder,{recursive:true});
  fs.writeFileSync(path.join(folder,name),JSON.stringify(data,null,2));
}
for(const [route,title,name] of [["/","Director's Room","director"],["/quality-studio.html","Quality Studio","quality"]]){
  test(name+" responsive layout, keyboard navigation, accessible controls",async({page})=>{
    const errors=[];
    page.on("pageerror",e=>errors.push(e.message));
    await page.goto(route);
    await expect(page.locator(".studio-nav [aria-current=page]")).toHaveText(title);
    await expect(page.locator("main h1")).toHaveCount(1);
    await page.keyboard.press("Tab");
    await expect(page.locator(".skip-link")).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(page.locator("#workspace")).toBeFocused();
    fs.mkdirSync(folder,{recursive:true});
    for(const width of [320,390,768,1100,1280,1440,1920]){
      await page.setViewportSize({width,height:900});
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width+1);
      const control=name==="director"?page.getByRole("button",{name:"Quick Check"}):page.getByLabel("Original video (MP4 / WebM)");
      await expect(control).toBeVisible();
      expect(await control.evaluate(e=>e.getBoundingClientRect().height)).toBeGreaterThanOrEqual(44);
      if(name==="director"){
        if(width>=1100){
          const [a,b,c]=await Promise.all(["#prompt-work","#verdict-work","#compiled-work"].map(id=>page.locator(id).boundingBox()));
          expect(a.x+a.width).toBeLessThanOrEqual(b.x+1);
          expect(a.x+a.width).toBeLessThanOrEqual(c.x+1);
          expect(b.y+b.height).toBeLessThanOrEqual(c.y+1);
        }
        await control.click({trial:true,timeout:5000});
      }
      if(width===390||width===1440){
        await page.evaluate(()=>window.scrollTo(0,0));
        await page.screenshot({path:path.join(folder,name+"-"+width+".png"),animations:"disabled"});
      }
    }
    expect(errors).toEqual([]);
  });
}
test("production prompt accepts valid constraints and blocks conflicting instructions",async({page})=>{
  await page.goto("/");
  const prompt=page.getByLabel("AI video prompt");
  await prompt.fill("Create a 10 second 16:9 video. Do not use background music.");
  await page.getByRole("button",{name:"Quick Check"}).click();
  await expect(page.locator("#status")).toContainText("LOCAL CHECK PASSED");
  await prompt.fill("Create a 10 second 16:9 video. No background music. Add subtle background music.");
  await page.getByRole("button",{name:"Quick Check"}).click();
  await expect(page.locator("#status")).toContainText("REVIEW / FIX REQUIRED");
});
test("local media, bilingual captions, evidence binding and review-only export",async({page})=>{
  const errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  await page.goto("/quality-studio.html");
  const codecs=await page.evaluate(()=>{
    const v=document.createElement("video");
    return {webm:v.canPlayType('video/webm; codecs="vp8"'),mp4:v.canPlayType('video/mp4; codecs="avc1.42E01E"')};
  });
  output("codec-capability.json",codecs);
  // Exercise an advertised supported codec. A second codec is probed below
  // when the engine reports support; unsupported formats are explicitly recorded.
  const supported=Object.keys(codecs).filter(k=>codecs[k]);
  expect(supported.length).toBeGreaterThan(0);
  const decodeResults={};
  for(const ext of Object.keys(codecs)){
    if(!codecs[ext]){decodeResults[ext]="not_advertised_by_browser";continue;}
    await page.locator("#videoFile").setInputFiles(path.join(__dirname,"compat."+ext));
    await expect.poll(()=>page.locator("#video").evaluate(v=>v.readyState>=2&&v.duration>1.5),{timeout:15000}).toBe(true);
    decodeResults[ext]="decoded";
    output("codec-decode.json",decodeResults);
    // Reset the document between codecs so prior decoded media cannot satisfy the next check.
    await page.reload();
  }
  output("codec-decode.json",decodeResults);
  const media=path.join(__dirname,"compat."+supported[0]);
  await page.locator("#videoFile").setInputFiles(media);
  await page.locator("#srtFile").setInputFiles({name:"source.srt",mimeType:"text/plain",buffer:Buffer.from(srt)});
  const report={stages:{acoustic_drift_1:{status:"completed",evidence:{
    audio_sha256:sha(fs.readFileSync(media)),reference_srt_sha256:sha(srt),model:"Synthetic compatibility fixture",
    cue_drift:[{cue:1,status:"drift_candidate",onset_error_ms:-200,acoustic_start_ms:300,acoustic_end_ms:600}],
    rows:[{cue:1,expected:"Ein",heard_candidate:"ein",start:.3,end:.4,status:"candidate_match"}]
  }}}};
  await page.locator("#reportFile").setInputFiles({name:"fixture.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(report))});
  await expect(page.locator("#status")).toContainText("1 source-bound");
  await expect(page.locator("#captionList button")).toHaveCount(2);
  await expect(page.locator("#captionList")).toContainText("اسم");
  await page.locator("#captionList button").first().click();
  await expect(page.getByRole("button",{name:"Apply manual timing"})).toBeEnabled();
  await expect(page.locator("#words")).toContainText("candidate_match");
  await page.locator("#start").fill("200");
  await page.getByRole("button",{name:"Apply manual timing"}).click();
  await expect(page.locator("#export")).toBeDisabled();
  await page.locator("#ack").check();
  await expect(page.locator("#export")).toBeEnabled();
  const download=page.waitForEvent("download");
  await page.locator("#export").click();
  const d=await download;
  expect(d.suggestedFilename()).toBe("REVIEW_ONLY.srt");
  expect(fs.readFileSync(await d.path(),"utf8")).toBe(srt.replace("00:00:00,100","00:00:00,200"));
  await page.locator("#reset").click();
  await expect(page.locator("#export")).toBeDisabled();
  await page.locator("#reportFile").setInputFiles({name:"wrong.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify({stages:{acoustic_drift_1:{status:"completed",evidence:{...report.stages.acoustic_drift_1.evidence,audio_sha256:"wrong"}}}}))});
  await expect(page.locator("#status")).toContainText("0 source-bound");
  await expect(page.locator("#seekAudio")).toBeDisabled();
  await page.locator("#captionList button").first().click();
  await page.locator("#playback-panel").scrollIntoViewIfNeeded();
  await page.screenshot({path:path.join(folder,"quality-bilingual-review.png"),animations:"disabled"});
  expect(errors).toEqual([]);
});
