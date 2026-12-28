from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
 b=p.chromium.launch(channel='msedge',headless=True)
 page=b.new_page(viewport={"width":900,"height":850})
 page.on('pageerror',lambda err:print('ERROR',err))
 page.goto(Path('TX-EQ.html').resolve().as_uri())
 panel=page.locator('canvas')
 page.click('#example',timeout=3000)
 panel.screenshot(path='example.png')
 print(page.inner_text('#info'))
 box=panel.bounding_box()
 def point(x,y):return (box['x']+x/480*box['width'],box['y']+y/272*box['height'])
 def tap(x,y):page.mouse.click(*point(x,y))
 def drag(x,y,a,b):
  page.mouse.move(*point(x,y));page.mouse.down();page.mouse.move(*point(a,b));page.mouse.up()
 for i in range(5):
  tap(45+96*i,183)
  assert page.evaluate('eq.selected()')==i
 tap(320,18)
 drag(427,98,427,45)
 assert page.evaluate('eq.gain(4)')==5
 drag(355,240,470,240)
 assert page.evaluate('eq.quality(4)')==100
 drag(355,240,240,240)
 assert page.evaluate('eq.quality(4)')==0
 tap(430,18)
 assert not page.evaluate('eq.enabled()')
 page.click('#save');tap(320,18);page.click('#load')
 assert page.evaluate('eq.gain(4)')==5
 import io,wave,struct,math
 buf=io.BytesIO()
 with wave.open(buf,'wb') as wav:
  wav.setparams((1,2,48000,0,'NONE',''))
  wav.writeframes(b''.join(struct.pack('<h',int(8000*math.sin(2*math.pi*320*n/48000))) for n in range(48000)))
 page.set_input_files('#file',dict(name='tone.wav',mimeType='audio/wav',buffer=buf.getvalue()))
 page.wait_for_function("filters.length===10 && audio.readyState>=2",timeout=4500)
 page.evaluate('audio.play()')
 page.wait_for_function('audio.currentTime>0.05',timeout=3000)
 page.click('#example')
 page.wait_for_function('filters[2].gain.value < -2.9')
 assert page.evaluate('filters.slice(0,5).map(b=>b.frequency.value)')==[70,160,320,2400,5000]
 print('Audio audition and browser controls passed')
 import json
 with page.expect_download() as download:
  page.click('#export')
 assert json.loads(download.value.path().read_bytes())==json.loads(Path('voice.json').read_text(encoding='utf-8-sig'))
 print('Panel export matches W1.2 input')
 page.fill('#frequency','1800');page.locator('#frequency').press('Enter')
 assert page.evaluate('eq.frequency(4)')==1800
 page.wait_for_function('Math.abs(filters[4].frequency.value-1800)<1')
 page.click('#save')
 tap(320,18)
 assert page.evaluate('eq.frequency(4)')==5000
 page.click('#load')
 assert page.evaluate('eq.frequency(4)')==1800
 page.click('#undo')
 assert page.evaluate('eq.frequency(4)')==5000
 page.click('#load')
 with page.expect_download() as download:page.click('#export')
 assert json.loads(download.value.path().read_bytes())['hz'][4]==1800
 page.evaluate("localStorage.setItem('txeq5',JSON.stringify([[1,10],[0,10],[0,10],[0,10],[0,10]]))")
 page.click('#load')
 assert page.evaluate('all.slice(0,5).map(i=>eq.frequency(i))')==[70,160,320,2400,5000]
 drag(180,20,190,20)
 assert page.evaluate('eq.frequency(4)')==5100
 print('Frequency editing, playback, save/recall, undo, export and legacy presets passed')
 tap(245,20);tap(455,180);tap(210,240)
 assert page.evaluate('eq.band_count()===10 && eq.gain_db(9)===5.5')
 page.click('#save')
 tap(245,20)
 page.wait_for_function('filters[9].gain.value<.01')
 page.click('#load')
 page.wait_for_function('eq.band_count()===10 && filters[9].gain.value>5.49')
 with page.expect_download() as download:page.click('#export')
 assert len(json.loads(download.value.path().read_bytes())['hz'])==10
 b.close()
