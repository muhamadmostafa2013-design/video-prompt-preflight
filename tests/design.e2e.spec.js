const {test,expect}=require("@playwright/test");
const fs=require("node:fs");
const path=require("node:path");
const output=path.join("test-results","design-previews");

for(const [pagePath,current] of [["/","Director's Room"],["/quality-studio.html","Quality Studio"]]){
  test("design navigation, local styling and responsive layout: "+current,async({page})=>{
    const errors=[];
    page.on("pageerror",e=>errors.push(e.message));
    await page.goto(pagePath);
    await expect(page.locator(".studio-nav [aria-current=page]")).toHaveText(current);
    await expect(page.locator("main#workspace h1")).toBeVisible();
    expect(await page.locator(".studio-brand").evaluate(e=>getComputedStyle(e).display)).toBe("inline-flex");
    const ids=await page.locator(".section-nav a").evaluateAll(links=>links.map(a=>a.getAttribute("href")));
    for(const id of ids){await expect(page.locator(id)).toHaveCount(1);}
    await page.keyboard.press("Tab");
    await expect(page.locator(".skip-link")).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(page.locator("#workspace")).toBeFocused();
    fs.mkdirSync(output,{recursive:true});
    for(const width of [320,390,768,1280,1440]){
      await page.setViewportSize({width,height:900});
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width+1);
      const control=page.locator(pagePath==="/"? "#analyzeBtn":"#videoFile");
      expect(await control.evaluate(e=>e.getBoundingClientRect().height)).toBeGreaterThanOrEqual(44);
      if(width===390||width===1440){
        await page.screenshot({path:path.join(output,(pagePath==="/"?"director":"quality")+"-"+width+".png"),fullPage:true,animations:"disabled"});
      }
    }
    expect(errors).toEqual([]);
  });
}
