const assert = require('node:assert/strict');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium}=require(process.env.PLAYWRIGHT_CORE || 'playwright-core');

(async()=>{
  const browser=await chromium.launch({channel:'msedge',headless:true});
  try {
    const page=await browser.newPage({viewport:{width:1320,height:940},offline:true});
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
    await page.goto(pathToFileURL(path.resolve('docs/dashboard.html')).href);
    assert.equal(await page.locator('.stat strong').first().innerText(),'82,370');
    assert.equal(await page.locator('.stat strong').nth(1).innerText(),'92.8%');
    assert.equal(await page.locator('#trend circle').count(),18);
    if (process.env.UPDATE_SCREENSHOTS === '1') await page.screenshot({path:'docs/overview.png',fullPage:true});
    await page.getByText('Monthly values',{exact:true}).click();
    assert.equal(await page.locator('#monthly tbody tr').count(),18);
    await page.locator('#month').selectOption('2018-03');
    assert.equal(await page.locator('.stat strong').first().innerText(),'6,912');
    assert.equal(await page.locator('.stat strong').nth(1).innerText(),'80.8%');
    assert.equal(await page.locator('#trend circle').count(),1);
    await page.locator('#origin').selectOption('SP');
    await page.locator('#destination').selectOption('RJ');
    await page.locator('#diagnostics-tab').click();
    assert.equal(await page.locator('#overview').isVisible(),false);
    assert.match(await page.locator('#routes tbody tr').first().innerText(),/SP → RJ/);
    assert.match(await page.locator('#sellers tbody tr').first().innerText(),/S-038/);
    await page.locator('#seller-state').selectOption('PR');
    assert.match(await page.locator('#sellers tbody tr').first().innerText(),/S-072/);
    await page.locator('#seller-state').selectOption('');
    await page.locator('#reset').focus();
    await page.keyboard.press('Enter');
    assert.match(await page.locator('#selection').innerText(),/82,370/);
    await page.locator('#route-sort').selectOption('rate');
    await page.locator('#route-min').selectOption('500');
    assert.match(await page.locator('#routes tbody tr').first().innerText(),/SP → RJ/);
    if (process.env.UPDATE_SCREENSHOTS === '1') await page.screenshot({path:'docs/diagnostics.png',fullPage:true});
    await page.locator('#origin').selectOption('AM');
    await page.locator('#destination').selectOption('AC');
    assert.match(await page.locator('#selection').innerText(),/^0 eligible orders/);
    assert.match(await page.locator('#routes').innerText(),/No routes meet/);
    await page.locator('#reset').click();
    await page.setViewportSize({width:390,height:844});
    for (const id of ['diagnostics','overview']) {
      await page.locator(`#${id}-tab`).click();
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth > innerWidth),false);
    }
    await page.getByText('Data coverage & definitions',{exact:true}).click();
    assert.match(await page.locator('#audit').innerText(),/99,441/);
    assert.deepEqual(errors,[]);
    console.log('Offline Edge QA passed: KPI reconciliation, view navigation, date/state filters, separate seller controls, keyboard reset, empty state, mobile overflow and console.');
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
