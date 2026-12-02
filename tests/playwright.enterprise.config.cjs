const {defineConfig}=require("@playwright/test");
const base=require("./playwright.config.cjs");
module.exports=defineConfig({
  ...base,
  testMatch:"**/studio.enterprise.spec.cjs",
  outputDir:"../enterprise-results/traces",
  timeout:120000,
  reporter:[["list"],["json",{outputFile:"enterprise-results/results.json"}]],
  use:{...base.use,browserName:"chromium",trace:"retain-on-failure",screenshot:"only-on-failure"}
});
