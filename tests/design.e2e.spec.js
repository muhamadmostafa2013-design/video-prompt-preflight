const {test,expect}=require("@playwright/test");
const fs=require("node:fs");
const path=require("node:path");
const output=path.join("test-results","design-previews");

for(const [pagePath,current] of [["/","Director's Room"],["/quality-studio.html","Quality Studio"]]){
  const name=pagePath==="/"?"director":"quality";
  test("capture actual browser design: "+current,async({page})=>{
    fs.mkdirSync(output,{recursive:true});
    for(const width of [390,1440]){
      await page.setViewportSize({width,height:width===390?844:960});
      await page.goto(pagePath);
      await page.screenshot({path:path.join(output,name+"-"+width+".png"),animations:"disabled"});
      await page.screenshot({path:path.join(output,name+"-"+width+"-full.png"),fullPage:true,animations:"disabled"});
    }
    if(name==="quality"){
      await page.locator("#videoFile").setInputFiles(path.join(__dirname,"e2e.webm"));
      await page.locator("#srtFile").setInputFiles({name:"fixture.srt",mimeType:"text/plain",buffer:Buffer.from("1\n00:00:00,100 --> 00:00:00,700\nEin Nomen\nاسم\n\n2\n00:00:00,800 --> 00:00:01,500\nEin Verb\nفعل\n")});
      await expect(page.locator("#captionList button")).toHaveCount(2);
      await page.locator("#captionList button").first().click();
      await expect.poll(()=>page.locator("#video").evaluate(v=>v.readyState>=2&&!v.seeking)).toBe(true);
      await page.locator("#playback-panel").scrollIntoViewIfNeeded();
      await page.screenshot({path:path.join(output,"quality-review-1440.png"),animations:"disabled"});
    }
  });
  test("design navigation, local styling and responsive layout: "+current,async({page})=>{
    const errors=[];
    page.on("pageerror",e=>errors.push(e.message));
    await page.goto(pagePath);
    await expect(page.locator(".studio-nav [aria-current=page]")).toHaveText(current);
    await expect(page.locator("main#workspace h1")).toBeVisible();
    // Flex items are blockified by the browser; verify actual layout and loaded theme.
    expect(["flex","inline-flex"]).toContain(await page.locator(".studio-brand").evaluate(e=>getComputedStyle(e).display));
    expect(await page.locator(".brand-mark").evaluate(e=>getComputedStyle(e).backgroundImage)).toContain("linear-gradient");
    await expect(page.locator(".depth-art svg")).toBeVisible();
    const ids=await page.locator(".section-nav a").evaluateAll(links=>links.map(a=>a.getAttribute("href")));
    for(const id of ids){await expect(page.locator(id)).toHaveCount(1);}
    await page.keyboard.press("Tab");
    await expect(page.locator(".skip-link")).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(page.locator("#workspace")).toBeFocused();
    for(const width of [320,390,768,1280,1440]){
      await page.setViewportSize({width,height:900});
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width+1);
      const control=page.locator(name==="director"?"#analyzeBtn":"#videoFile");
      expect(await control.evaluate(e=>e.getBoundingClientRect().height)).toBeGreaterThanOrEqual(44);
    }
    expect(errors).toEqual([]);
  });
}


test("desktop workbench panels never overlap and actions are reachable",async({page})=>{
  await page.goto("/");
  for(const width of [1100,1280,1440,1920]){
    await page.setViewportSize({width,height:900});
    const [prompt,verdict,compiled]=await Promise.all(["#prompt-work","#verdict-work","#compiled-work"].map(id=>page.locator(id).boundingBox()));
    expect(prompt).not.toBeNull();
    expect(verdict).not.toBeNull();
    expect(compiled).not.toBeNull();
    expect(prompt.x+prompt.width).toBeLessThanOrEqual(verdict.x+1);
    expect(prompt.x+prompt.width).toBeLessThanOrEqual(compiled.x+1);
    expect(verdict.y+verdict.height).toBeLessThanOrEqual(compiled.y+1);
    for(const id of ["#analyzeBtn","#tripleBtn","#optimizeBtn","#copyBtn"]){
      await page.locator(id).click({trial:true,timeout:5000});
    }
  }
});

test("mobile decoration yields space to production and review controls",async({page})=>{
  await page.setViewportSize({width:390,height:844});
  for(const route of ["/","/quality-studio.html"]){
    await page.goto(route);
    await expect(page.locator(".depth-art")).toBeHidden();
    const hero=await page.locator(".depth-hero").boundingBox();
    const nav=await page.locator(".section-nav").boundingBox();
    expect(hero.height).toBeLessThan(640);
    expect(nav.y).toBeLessThan(844);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(391);
  }
});

test("keyboard and touch sized controls remain available in reduced motion",async({page})=>{
  await page.emulateMedia({reducedMotion:"reduce"});
  await page.setViewportSize({width:390,height:844});
  await page.goto("/");
  expect(await page.locator("html").evaluate(e=>getComputedStyle(e).scrollBehavior)).toBe("auto");
  await page.keyboard.press("Tab");
  await expect(page.locator(".skip-link")).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#workspace")).toBeFocused();
  await page.locator("#promptInput").fill("Create an 8 second 16:9 video. No background music.");
  await page.locator("#analyzeBtn").click();
  await expect(page.locator("#status")).toContainText("LOCAL CHECK PASSED");
});


test("accessible names and keyboard scrolling preserve visible labels",async({page})=>{
  await page.goto("/");
  await expect(page.locator(".studio-brand")).toHaveAccessibleName(/VPP\s+Studio\s+Video production intelligence/i);
  await expect(page.getByRole("group",{name:"Director review findings"})).toBeVisible();
  await expect(page.getByRole("group",{name:"Music preflight findings"})).toBeVisible();
  await page.locator("details.advanced > summary").click();
  for(const [id,label] of [["compiledOutput","Final cut prompt"],["musicQaPrompt","Music generator prompt"],["sceneOutput","Scene diagnostics"]]){
    const region=page.getByRole("region",{name:label,exact:true});
    await expect(region).toHaveAttribute("id",id);
    await expect(region).toHaveAttribute("tabindex","0");
    await region.focus();
    await expect(region).toBeFocused();
  }
  // Synthetic long output verifies that a keyboard user can scroll the
  // existing bounded result region without needing a pointer.
  const result=page.locator("#compiledOutput");
  await result.evaluate(e=>{e.textContent=Array.from({length:120},(_,i)=>"Review line "+i).join("\n");});
  await result.focus();
  expect(await result.evaluate(e=>e.scrollHeight>e.clientHeight)).toBe(true);
  await page.keyboard.press("PageDown");
  await expect.poll(()=>result.evaluate(e=>e.scrollTop)).toBeGreaterThan(0);
  await page.goto("/quality-studio.html");
  await expect(page.locator(".studio-brand")).toHaveAccessibleName(/VPP\s+Studio\s+Video production intelligence/i);
  await expect(page.getByRole("group",{name:"Current draft captions"})).toHaveCount(1);
  await expect(page.locator("#caption")).toHaveAttribute("dir","auto");
});
