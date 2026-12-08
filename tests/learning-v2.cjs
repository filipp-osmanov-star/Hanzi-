const {chromium}=require('playwright');
const assert=require('node:assert/strict');

(async()=>{
 const browser=await chromium.launch({...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{ }),args:['--no-sandbox']});
 const page=await browser.newPage({viewport:{width:390,height:844}});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('dialog',d=>d.accept());
 await page.route('https://telegram.org/**',r=>r.abort());
 await page.goto(process.env.HANZI_TEST_URL||'http://127.0.0.1:8000/');
 const goto=async tab=>{
  await page.locator('#menu-toggle').click();
  await page.locator('[data-tb="'+tab+'"]').click();
 };
 await goto('studyplus');
 assert.equal(await page.locator('[data-hx-lesson]').count(),5);
 await page.locator('[data-hx-lesson="16"]').click();
 assert.equal(await page.locator('.hx-vocab').count(),36);
 await page.locator('.hx-vocab summary').first().click();
 assert.match(await page.locator('.hx-vocab').first().innerText(),/我现在在学校/);
 await page.locator('.hx-vocab [data-hx-mark][data-rating="know"]').first().click();
 await page.locator('[data-hx-tab="cards"]').click();
 assert.equal(await page.locator('.hx-flashcard').count(),1);
 await page.locator('#hx-flip').click();
 assert.match(await page.locator('.hx-flashcard').innerText(),/xiànzài/);
 await page.locator('#hx-next').click();
 await page.locator('[data-hx-tab="quiz"]').click();
 assert.equal(await page.locator('[data-hx-answer]').count(),4);
 await page.locator('[data-hx-answer]').first().click();
 assert.equal(await page.locator('.hx-feedback').count(),1);
 await page.locator('[data-hx-tab="examples"]').click();
 assert(await page.locator('.hx-example').count()>0||await page.locator('.card .zh').count()>0);
 await goto('prep');
 assert.equal(await page.locator('[data-cx-section]').count(),7);
 assert.match(await page.locator('.px-head').innerText(),/чистый вариант/);
 await page.locator('#cx-practice').click();
 await page.locator('#cx-answer').fill('安静');
 await page.locator('#cx-check').click();
 assert.match(await page.locator('#cx-model').innerText(),/Правильно/);
 await page.locator('#cx-home').click();
 await page.locator('#cx-mock').click();
 assert.equal(await page.locator('#cx-model').count(),0);
 assert.match(await page.locator('#cx-clock').innerText(),/\d\d:\d\d/);
 await page.locator('#cx-jump').selectOption('65');
 await page.locator('#cx-next').click();
 assert.match(await page.locator('#cx-score').innerText(),/0\s*\/\s*100/);
 await page.reload();
 await goto('prep');
 await page.locator('#cx-resume').click();
 assert.match(await page.locator('#cx-score').innerText(),/0\s*\/\s*100/);
 for(const width of [320,390,768,1280]){
  await page.setViewportSize({width,height:800});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'horizontal scroll at '+width);
 }
 assert.deepEqual(errors,[]);
 await browser.close();
 console.log('PASS: lesson catalog, per-lesson vocabulary and examples, flashcards, mini-quiz, clean exam, graded answer, timer, saved result, responsive viewports');
})().catch(err=>{console.error(err);process.exit(1)});
