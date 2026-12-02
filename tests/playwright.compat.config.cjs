const {defineConfig}=require("@playwright/test");
const base=require("./playwright.config.cjs");
const browser=process.env.VPP_COMPAT_BROWSER||"firefox";
if(!["firefox","webkit","msedge"].includes(browser))throw new Error("Unsupported compatibility target");
module.exports=defineConfig({
  ...base,
  testMatch:"**/studio.compat.spec.cjs",
  outputDir:"../compat-results",
  timeout:60000,
  reporter:[["list"],["json",{outputFile:"compat-results/results.json"}]],
  use:{
    ...base.use,
    browserName:browser==="msedge"?"chromium":browser,
    ...(browser==="msedge"?{channel:"msedge"}:{}),
    screenshot:"only-on-failure",
    trace:"retain-on-failure"
  }
});
