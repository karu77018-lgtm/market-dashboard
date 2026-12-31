/* Generated page regression gate: real exported data, desktop and iPhone widths. */
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {spawn}=require('node:child_process');
const {chromium}=require('playwright');
const root=require('node:path').resolve(__dirname,'..');
const index=JSON.parse(fs.readFileSync(root+'/market-history/index.json'));
const mc=JSON.parse(fs.readFileSync(root+'/data/mc57.json'));
const server=spawn('python',['-m','http.server','8798','--bind','127.0.0.1'],{cwd:root,stdio:'ignore'});
const url=process.env.MARKET_UI_URL||'http://127.0.0.1:8798/source-mc57.html';
async function verify(page,width){
  await page.setViewportSize({width,height:900});
  const requests=[],errors=[]; page.on('request',r=>requests.push(r.url())); page.on('pageerror',e=>errors.push(e.message));
  await page.goto(url,{waitUntil:'networkidle'});
  assert.equal(await page.locator('.mh-tools button:disabled').count(),0,'no unavailable period choices');
  const sparks=page.locator('svg.spark');
  assert(await sparks.count()>0,'legacy macro sparklines present');
  const noAxis=await sparks.evaluateAll(items=>items.filter(e=>!e.nextElementSibling?.classList.contains('mh-spark-axis')).length);
  assert.equal(noAxis,0,'every legacy time sparkline has observation date axis');
  const narrowAxes=await sparks.evaluateAll(items=>items.filter(e=>{const r=e.getBoundingClientRect(),a=e.nextElementSibling?.getBoundingClientRect();return r.width>0&&(!a||a.width<r.width*.8);}).length);
  assert.equal(narrowAxes,0,'date axes span their graph including grid rate cards');
  // tabs shown under another tab's name keep a hidden link (scripts/tab_layout.py); goTab opens the group
  const tabs=page.locator('nav a.tabx:not(.tl-hid)'),links=page.locator('nav a.tabx');
  const open=id=>page.evaluate(id=>goTab(id),id);
  const grouped=await page.locator('nav a.tl-hid').count();
  const hasNarr=await page.locator('nav a[href="#t-narr"]').count();
  const hasBlue=await page.locator('nav a[href="#t-blue"]').count();
  const hasStage=await page.locator('nav a[href="#t-stage"]').count();
  const hasFind=await page.locator('nav a[href="#t-find"]').count();
  assert.equal(await links.count(),13+hasNarr+hasBlue+hasStage+hasFind+await page.locator('nav a[href="#t-lead"]').count(),'all tabs including Jev, Themes, track record and archive (+Narrative when its data loaded)');
  if(hasBlue) assert.equal(await page.locator('#t-blue #bm-heat').count(),1,'theme map card on the 青の地図 tab');
  if(hasStage){
    await open('t-stage');
    assert(await page.locator('#t-stage').isVisible(),'grouped tab opens: stage');
    assert(await page.locator('#t-stage #sg-board .sg-tk').count()>50,'stage board lists the stocks');
    await page.locator('#t-stage #sg-board .sg-tk').first().click();
    // same ticker detail as every other tab; the weekly chart with the 30-week line opens from its button
    await page.waitForFunction(()=>document.getElementById('dov-bg').classList.contains('open')&&document.querySelector('#mc57-candle svg'));
    assert.equal(await page.locator('#dov-tk').textContent(),await page.locator('#t-stage #sg-board .sg-tk').first().textContent(),'stage name opens its own detail');
    await page.locator('#dov-week').click();
    await page.waitForFunction(()=>document.querySelectorAll('#sg-pv path').length===2);
    await page.locator('#sg-px').click();
    await page.evaluate(()=>hideDet());
    for(const b of await page.locator('#t-stage .sg-tabs button').all()){
      await b.click();
      assert(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)<=1,'stage lists fit the width '+width);
    }
  }
  if(hasFind){
    await open('t-find');
    assert(await page.locator('#t-find').isVisible(),'grouped tab opens: find');
    await page.waitForFunction(()=>/対象/.test(document.getElementById('fd-n').textContent));
    await page.locator('#t-find [data-p="pull"]').click();
    const many=+(await page.locator('#fd-n b').textContent());
    await page.locator('#t-find .fd-e>summary').click();
    await page.locator('#t-find select[data-k="dv"]').selectOption('5');
    assert(+(await page.locator('#fd-n b').textContent())<=many,'another condition never adds stocks');
    await page.locator('#fd-t').fill('panw');await page.locator('#fd-go').click();
    assert.equal(await page.locator('#fd-c li').count(),10,'one-name check lists its ten points');
    assert(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)<=1,'finder fits the width '+width);
    await page.locator('#t-find [data-p="line"]').click();
  }
  if(hasNarr) assert.equal(await page.locator('#t-narr #nv-stage-us').count(),1,'narrative ledger card on the Narrative tab');
  assert.match(await page.locator('#rules-card').textContent(), /最大6銘柄/);
  assert.match(await page.locator('#rules-card').textContent(), /初回は総資産の20%（QQQが52週高値から2%以内の日は1\/12/);
  assert.match(await page.locator('#mc57-swing-screener').textContent(), /通常スイング最大6銘柄/);
  assert.match(await page.locator('#track-record-card').textContent(), /最大6銘柄/);
  assert.match(await page.locator('#rules-card').textContent(), /成績（単年）/);
  assert.match(await page.locator('#rules-card').textContent(), /年率55\.0%/);
  assert.match(await page.locator('#rules-card').textContent(), /個別株の合計は総資産の100%まで/);
  assert.equal(await page.locator('[data-rule="swing-v3.1-tqqq-sleeve"]').count(),0);

  assert.equal(await page.locator('.mh-card [data-window="2y"][aria-pressed="true"]').count(),await page.locator('.mh-card[data-history-key]').count());
  assert(!requests.some(u=>/-(?:5|10)y\.json/.test(u)),'initial page must not request 5/10Y');
  for(let i=0;i<await tabs.count();i++){
    const href=await tabs.nth(i).getAttribute('href');await tabs.nth(i).click();
    assert(await page.locator(href).isVisible(),'tab remains visible: '+href);
    const pageOverflow=await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
    assert(pageOverflow<=1,'all tabs fit viewport '+width+' '+href+' overflow='+pageOverflow);
  }
  await open('t-jev');
  await page.waitForFunction(()=>document.querySelector('#t-jev').dataset.rankingState);
  const ranking=JSON.parse(fs.readFileSync(root+'/data/jev-ranking.json'));
  const metaHash=await page.locator('meta[name="dashboard-source-sha256"]').getAttribute('content');
  const expectedState=ranking.session_date===mc.session_date&&ranking.source_html_sha256===metaHash?'current':'previous';
  assert.equal(await page.locator('#t-jev').getAttribute('data-ranking-state'),expectedState,'session/hash freshness');
  // a day with no swing candidates has an empty ranking table; only check the layout when a row exists
  if(await page.locator('.jev-table tbody tr .jev-score').count()){
    const scoreBox=await page.locator('.jev-table tbody tr:first-child .jev-score').boundingBox();
    assert(scoreBox&&scoreBox.x+scoreBox.width<=width,'Jev expected value initially visible '+width);
  }
  assert(await page.locator('.core-table-wrap').count()>=2,'Core 12 tables contained');
  assert.equal(await page.locator('nav a.tabx', {hasText:'Core 12'}).count(),0,'Core 12 tab renamed to archive');
  assert.equal(await page.locator('#t-port #archive-intro').count(),1,'Core 12 and old rule live in the archive tab');
  assert.equal(await page.locator('#t-alloc .emergency, #t-today #archive-intro').count(),0,'archived cards left Positions/Setups');
  assert.equal(await page.locator('#t-themes #mc57-theme-gate').count(),1,'theme gate lives on Themes');
  assert.equal(await page.locator('#t-rotation #mc57-trend-leaders').count(),0,'trend template card is not on Rotation');
  assert(grouped>=2,'grouped tabs are on: the layout step ran');
  assert.equal(await page.locator('#t-lead #mc57-breakout-health, #t-rs #rs-lines, #t-rs #rsline-lead').count(),3,'leaders and RS lines each on their tab');
  assert.equal(await page.locator('#t-weekly .card h2:has-text("信用と金利"), #t-weekly .card h2:has-text("ネット流動性")').count(),2,'one tab for macro');
  if(await page.locator('#mc57-trend-leaders').count()){
    await open('t-lead');
    assert.equal(await page.locator('#t-lead #mc57-trend-leaders').count(),1,'trend template card lives with the leaders');
    const tt=await page.locator('#mc57-trend-leaders').evaluate(e=>[e.scrollWidth,e.clientWidth]);
    assert(tt[0]<=tt[1]+1,'trend template card fits the width');
  }
  assert.equal(await page.locator('#t-record #track-record-card').count(),1,'track record tab present');
  assert.equal(await page.locator('#t-rotation #mc57-theme-gate, #t-rotation #index-internals-divergence').count(),0,'Rotation keeps money-flow cards only');
  assert(await page.locator('#tqqq-rule-card').isVisible(),'TQQQ rule card at the top');
  const savedLedger=JSON.parse(fs.readFileSync(root+'/track-record/signals.json'));
  const savedHolding=savedLedger.modeled_portfolio || savedLedger.current_portfolio || savedLedger.portfolio_history?.at(-1)?.portfolio || savedLedger.portfolio;
  if(savedHolding?.equity?.length>1){
    assert((await page.locator('#tqqq-rule-card .tqr-leg').textContent()).includes('個別株'),'available model holdings must not disappear');
    // holding names when the model holds stocks; "今の比率" when it has sold everything (0%)
    assert.match(await page.locator('#tqqq-rule-card .tqr-how').textContent(), /ルール運用の今の(保有|比率)/);
    assert.match(await page.locator('#tqqq-rule-card .tqr-big').textContent(), /目標配分/);
    assert(!(await page.locator('#tqqq-rule-card').textContent()).includes('SHA'),'no provenance dump in the top card');
  }

  assert.equal(await page.locator('#t-port #taCard, #t-port #sarPill').count(),2,'NQ signal cards live in the archive');
  assert.equal(await page.locator('#t-market #sarPill, #t-weekly .card:has-text("レバレッジ・コンディション")').count(),0,'NQ/leverage cards left Daily/Weekly');
  await page.locator('nav a[href="#t-port"]').click();
  assert((await page.locator('#taExpo').innerText()).includes('目標露出（上限）'));
  assert(!(await page.locator('#taExpo').innerText()).includes('フル投資'));
  assert(await page.locator('#taEst').isVisible(),'estimated NQ explicitly visible');
  await page.evaluate(()=>setNQ('Blue'));
  assert(!(await page.locator('#taExpo').innerText()).includes('フル投資'),'manual NQ also uses upper-limit labels');
  assert(!(await page.locator('#taEst').isVisible()),'manual confirmation removes estimated badge');
  await page.locator('nav a[href="#t-rotation"]').click();
  assert.match(await page.locator('#t-rotation .card h2').first().textContent(),/資金フロー/,'the RRG comes first on Rotation');
  for(const key of ['leadership','concentration','relative']){
    const card=page.locator('#t-rotation [data-history-key="'+key+'"]');
    const initial=JSON.parse(fs.readFileSync(root+'/market-history/'+index.files[key]['2y']));
    if(Object.values(initial.availability).some(x=>x.status!=='READY')){assert.equal(await card.count(),0,'unavailable initial chart hidden: '+key);continue;}
    for(const win of ['2y','5y','10y']){
      const j=JSON.parse(fs.readFileSync(root+'/market-history/'+index.files[key][win]));
      if(Object.values(j.availability).some(x=>x.status!=='READY')){assert.equal(await card.locator('[data-window="'+win+'"]').count(),0);continue;}
      await card.locator('[data-window="'+win+'"]').click();
      await page.waitForFunction(({key,win})=>document.querySelector('#t-rotation [data-history-key="'+key+'"]').dataset.loadedWindow===win,{key,win});
      assert(await card.locator('.mh-plot svg').isVisible());
      const ticks=await card.locator('.mh-plot svg text').allTextContents();
      assert.equal(new Set(ticks).size,ticks.length,'unique readable y-axis labels: '+key);
      if(key.startsWith('mc57-group-'))assert(ticks.every(v=>Number(v)>=0&&Number(v)<=100),'participation axis stays 0..100');
      assert(!(await card.locator('.mh-status').innerText()).includes('DATA UNAVAILABLE'));
      for(const [label,a] of Object.entries(j.series)){
        const normalized=await page.evaluate(a=>window.MarketHistory.normalize(a),a);
        assert.equal(normalized.find(Number.isFinite),100,label+' normalized period start');
      }
    }
  }
  const heat=page.locator('#t-rotation [data-history-key="gics11"]');
  const heatAvailable=[21,63,126].every(h=>JSON.parse(fs.readFileSync(root+'/market-history/'+index.files.gics11[h]['2y'])).status==='READY');
  if(!heatAvailable)assert.equal(await heat.count(),0,'unavailable heatmap hidden');
  for(const horizon of heatAvailable?[21,63,126]:[])for(const win of ['2y','5y','10y']){
    const expected=JSON.parse(fs.readFileSync(root+'/market-history/'+index.files.gics11[horizon][win]));
    if(expected.status!=='READY'){assert.equal(await heat.locator('[data-window="'+win+'"]').count(),0,'incomplete GICS period hidden');continue;}
    await heat.locator('[data-horizon="'+horizon+'"]').click();
    await heat.locator('[data-window="'+win+'"]').click();
    await page.waitForFunction(({horizon,win})=>{const c=document.querySelector('[data-history-key="gics11"]');return c.dataset.loadedHorizon===String(horizon)&&c.dataset.loadedWindow===win;},{horizon,win});
    const j=JSON.parse(fs.readFileSync(root+'/market-history/'+index.files.gics11[horizon][win]));
    assert.equal(await heat.locator('tbody tr').count(),11);
    const displayed=await heat.locator('tbody tr td:first-child').allTextContents();
    assert.deepEqual(displayed.map(Number),Array.from({length:11},(_,i)=>i+1));
    assert.deepEqual(j.rows.at(-1).ranks,j.current.ranks,'heatmap latest and rank flow share ranks');
    const top=Object.keys(j.current.ranks).filter(k=>j.current.ranks[k]<=3).map(k=>j.sectors[k]);
    const bottom=Object.keys(j.current.ranks).filter(k=>j.current.ranks[k]>=9).map(k=>j.sectors[k]);
    const flow=await heat.locator('.mh-rank-flow').innerText();
    for(const s of [...top,...bottom])assert(flow.includes(s));
    assert.equal(await heat.locator('.mh-top').count(),3);assert.equal(await heat.locator('.mh-bottom').count(),3);
  }
  const overflow=await page.locator('#t-rotation .mh-card').evaluateAll(cards=>cards.filter(c=>{const r=c.getBoundingClientRect();return r.left< -1||r.right>innerWidth+1;}).map(c=>c.dataset.historyKey));
  assert.deepEqual(overflow,[],'new cards fit viewport '+width);
  await page.locator('nav a[href="#t-market"]').click();
  assert.equal(await page.locator('#mc57-component-fold').getAttribute('open'),null,'component charts collapsed initially');
  assert.equal(await page.locator('.mh-card[data-history-key="leadership"]').count(),1,'size leadership is shown once, on Rotation');
  await page.locator('#mc57-component-fold > summary').click();
  for(const key of ['vixcycle','credit','defensive','vixterm','indices','mc57-group-0','mc57-group-1','mc57-group-2','mc57-group-3']){
    if(!index.files[key])continue;
    const card=page.locator('.mh-existing[data-history-key="'+key+'"],.mh-card[data-history-key="'+key+'"]');
    if(!await card.count())continue;
    await open(await card.evaluate(c=>c.closest('section').id));   // each chart sits on the tab of its subject
    if(key.startsWith('mc57-group-')&&await page.locator('#mc57-component-fold').getAttribute('open')===null)await page.locator('#mc57-component-fold > summary').click();
    for(const win of ['2y','5y','10y']){
      const data=JSON.parse(fs.readFileSync(root+'/market-history/'+index.files[key][win]));
      if(Object.values(data.availability).some(v=>v.status!=='READY')){assert.equal(await card.locator('[data-window="'+win+'"]').count(),0);continue;}
      await card.locator('[data-window="'+win+'"]').click();
      await page.waitForFunction(({key,win})=>document.querySelector('.mh-existing[data-history-key="'+key+'"],.mh-card[data-history-key="'+key+'"]').dataset.loadedWindow===win,{key,win});
      assert(await card.locator('.mh-plot svg').isVisible());
      const ticks=await card.locator('.mh-plot svg text').allTextContents();
      assert.equal(new Set(ticks).size,ticks.length,'distinct y-axis labels: '+key);
      if(key.startsWith('mc57-group-'))assert(ticks.every(v=>Number(v)>=0&&Number(v)<=100),'0..100 bounded participation');
    }
  }
  await open('t-market');
  const vix=page.locator('.vixcy .mh-plot');
  if(await vix.count()){const box=await vix.evaluate(el=>{const r=el.getBoundingClientRect(),v=el.querySelector('svg').getBoundingClientRect();return {host:r.bottom,svg:v.bottom};});assert(box.svg<=box.host+1,'VIX chart not cropped');}
  const current=page.locator('[data-history-key="mc57"]');
  const ratio=await current.locator('.mh-plot svg').evaluate(s=>{const b=s.getBoundingClientRect(),v=s.viewBox.baseVal;return {actual:b.height/b.width,expected:v.height/v.width};});
  assert(Math.abs(ratio.actual-ratio.expected)<.003,'MC57 keeps original aspect ratio, no fixed tall stretch');
  assert.equal(await page.locator('.mh-history-note:not(details .mh-history-note)').count(),0,'history explanations are tucked into reading details');
  for(const win of ['2y','5y','10y']){
    await current.locator('[data-window="'+win+'"]').click();
    await page.waitForFunction(win=>document.querySelector('[data-history-key="mc57"]').dataset.loadedWindow===win,win);
    assert.equal(await current.locator('svg path').getAttribute('stroke'),'#34d399','original MC57 line color every period');
    const j=JSON.parse(fs.readFileSync(root+'/market-history/'+index.files.mc57[win]));
    assert.equal(j.dates.at(-1),mc.session_date);assert.equal(j.series.MC57.at(-1),mc.mc57);
    assert.deepEqual(await current.locator('.mh-score-band').evaluateAll(es=>es.map(e=>[e.getAttribute('fill'),e.getAttribute('opacity')])),[['#df5454','0.07'],['#d97936','0.07'],['#7f7c70','0.07'],['#25c25f','0.07'],['#1e9b4c','0.07']],'legacy MC57 score background retained every period');
  }
  const group=page.locator('.mh-card[data-history-key="mc57-group-0"]');
  const seriesButtons=group.locator('[data-series-toggle]');
  assert.equal(await seriesButtons.count(),4);
  const originalPaths=await group.locator('svg path').count();
  await seriesButtons.nth(0).click();assert.equal(await group.locator('svg path').count(),originalPaths-1);
  await seriesButtons.nth(0).click();assert.equal(await group.locator('svg path').count(),originalPaths);
  for(let i=0;i<4;i++)await seriesButtons.nth(i).click();
  assert.equal(await group.locator('svg path').count(),1,'last visible series cannot be hidden');
  const spacing=await group.evaluate(c=>c.querySelector(':scope > .sub').getBoundingClientRect().top-c.querySelector('.mh-plot > .dax').getBoundingClientRect().bottom);
  assert(spacing>=7,'date labels separated from description');
  const text=await page.locator('.mkt20-read').first().innerText();
  assert(!/Blue|Green|Yellow|Red|地合いは青/.test(text),'commentary independent of NQSAR');
  await page.route('**/data/jev-ranking.json',route=>route.fulfill({json:{...ranking,source_html_sha256:'wrong-source-hash'}}));
  await page.reload({waitUntil:'networkidle'});
  await open('t-jev');
  await page.waitForFunction(()=>document.querySelector('#t-jev').dataset.rankingState==='previous');
  assert((await page.locator('.jev-asof').innerText()).includes('前回分'),'stale results clearly labelled');
  await page.unroute('**/data/jev-ranking.json');
  assert.deepEqual(errors,[],'no JS errors across all tabs and manual NQ controls');
  await page.screenshot({path:root+'/work/market-ui-'+width+'.png',fullPage:false});
  console.log('PASS desktop/mobile, 13 tabs, MC57 3 windows, leadership/cap/relative 3 windows, GICS available combinations (unavailable hidden), normalized=100, viewport='+width);
}
(async()=>{
  let browser;
  try{
    for(let i=0;i<50;i++){try{if((await fetch('http://127.0.0.1:8798')).ok)break;}catch{}await new Promise(r=>setTimeout(r,100));}
    browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_EXECUTABLE_PATH||undefined,args:['--no-sandbox','--disable-dev-shm-usage']});
    for(const width of [1348,390,375,430]){const page=await browser.newPage();await verify(page,width);await page.close();}
  }finally{if(browser)await browser.close();server.kill();}
})().catch(e=>{console.error(e);process.exitCode=1;});
