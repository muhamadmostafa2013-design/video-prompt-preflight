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
