"""Run against an isolated demo process with real Chromium."""
import offline
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import date, timedelta

import re
from playwright.sync_api import sync_playwright, expect


def run(browser,width,check_range=False):
    page=browser.new_page(viewport=dict(width=width,height=900))
    page.route('**/*',lambda r:r.continue_() if r.request.url.startswith('http://127.0.0.1:8477/') else r.abort())
    errors=[]
    page.on('pageerror',lambda e: errors.append(e))
    page.set_default_timeout(5000)
    page.goto('http://127.0.0.1:8477')
    def button(label):
        page.get_by_role('button',name=label,exact=True).first.click()
    def enter(k,v):
        page.locator('[name="'+k+'"]').first.fill(v)
    button('A family beach trip')
    page.get_by_text('Check the details below.',exact=False).wait_for()
    enter('origin','07088')
    origin=page.locator('[name=origin]')
    expect(page.locator('#origins [role=option]')).to_have_count(1)
    origin.press('ArrowDown')
    origin.press('Enter')
    expect(origin).to_have_value('Union, NJ 07088')
    button('Minimize')
    expect(page.locator('main .thread')).not_to_be_visible()
    expect(origin).to_have_value('Union, NJ 07088')
    button('Mia')
    expect(page.locator('main .thread')).to_be_visible()
    enter('origin','Newark')
    page.locator('[name=dateMode]').select_option('Undecided')
    expect(page.locator('[name=start]')).not_to_be_visible()
    expect(page.locator('[name=duration]')).to_be_visible()
    page.locator('[name=dateMode]').select_option('Exact dates')
    expect(page.locator('[name=duration]')).not_to_be_visible()
    expect(page.locator('[name=loyalty]')).not_to_be_visible()
    button('Add Rooms')
    expect(page.locator('[name=rooms]')).to_have_value('2')
    button('Remove Rooms')
    expect(page.locator('[data-age]')).to_have_count(0)
    button('Remove Adults')
    button('Remove Adults')
    button('Add Children')
    button('Add Children')
    expect(page.locator('[data-age]')).to_have_count(2)
    expect(page.locator('[data-must][value="Adults only"]')).to_be_disabled()
    page.locator('[data-age]').first.select_option('0')
    expect(page.locator('[data-age]').first).to_have_value('0')
    expect(page.get_by_label('Infant seating')).to_be_visible()
    page.get_by_label('Infant seating').select_option('On lap')
    page.locator('[data-age]').first.select_option('8')
    expect(page.locator('[name=seating]')).not_to_be_visible()
    expect(page.locator('[data-step=kids]').first).to_have_accessible_name('Remove Children')
    page.locator('[data-age]').last.select_option('12')
    expect(page.locator('[name=ages]')).to_have_value('8, 12')
    expect(page.locator('[name=party]')).to_have_value('4')
    enter('start',str(date.today()+timedelta(days=90)))
    enter('end',str(date.today()+timedelta(days=97)))
    enter('budget','6000')
    if check_range:
        def prices(route):
            response=route.fetch()
            rows=response.json()
            for row in rows:
                row['estimate']=dict(amount=4300,high=4900,checked='2026-12-25T01:37')
            route.fulfill(response=response,json=rows)
        page.route('**/api/options',prices)
        button('Find options')
        card=page.locator('.resultCard').first
        expect(card).to_contain_text('$4,300 – $4,900')
        expect(card).to_contain_text('Estimated flights + stay for 4')
        expect(card).not_to_contain_text('01:37')
        expect(card).not_to_contain_text('reported hotel taxes')
        assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
        button('Details')
        expect(page.locator('main')).to_contain_text('reported hotel taxes')
        assert not errors,errors
        page.close()
        return
    button('Find options')
    page.locator('.routeTabs').get_by_role('button',name='JFK',exact=True).click()
    button('Explore Orlando')
    button('← Return to Bahamas')
    expect(page.locator('.resultCard').first).to_contain_text('Why it fits')
    expect(page.locator('.resultCard').first).not_to_contain_text('$')
    button('Details')
    expect(page.locator('aside .thread')).to_have_count(0)
    button('← All options')
    button('Select for quote')
    button('Select for quote')
    button('Compare selected')
    page.get_by_role('heading',name='Compare vacations').wait_for()
    button('Request quotes (2)')
    enter('name','Example Family')
    page.locator('[name=consent]').check()
    button('Submit request')
    button('Done')
    button('Sign in')
    def advisor(route):
        real=route.fetch()
        view=real.json()
        view['health'].update(flights=True,flightLimit=120)
        route.fulfill(response=real,json=view)
    page.route('**/api/login',advisor)
    button('Open advisor demo')
    page.locator('[data-act=trip]').last.click()
    page.unroute('**/api/login')
    def inquiry(key):
        if width<701:
            page.locator('#deskJump').select_option(key)
        else:
            page.locator('[data-act=desk][data-value='+key+']').click()
    expect(page.locator('.nextAction')).to_be_visible()
    expect(page.locator('#desk-Brief .tripFacts').first).to_contain_text('2 adults · 2 children')
    inquiry('Research')
    expect(page.locator('#desk-Research')).to_be_visible()
    inquiry('Rates')
    expect(page.locator('[data-op=market] [name=arrival]')).to_have_value('NAS')
    def example(route):
        fields=route.request.post_data_json
        assert fields['origin']=='EWR,JFK,LGA'
        result=dict(start='2027-11-06',end='2027-11-13',ages=[8,12],party=4,origin='EWR',arrival='NAS',area='Nassau',
                    air=dict(checked='2026-12-22T22:30',rows=[dict(title='Test flight',total=800,origin='EWR',arrival='NAS',depart='2027-11-06 09:00',land='2027-11-07 13:00',stops=1),
                        dict(title='Nonstop flight',returnRef='sample',total=920,origin='JFK',arrival='NAS',depart='2027-11-06 09:00',land='2027-11-06 13:00',stops=0)]),
                    stay=dict(checked='2026-12-22T22:30',rows=[dict(title='Private test provider',total=1600,taxes=True)]))
        route.fulfill(json=dict(calls=2,searches=[result]))
    page.route('**/api/market',example)
    button('Check live rates')
    expect(page.locator('#rateTotal')).to_contain_text('2,400')
    expect(page.locator('#rateTotal')).to_contain_text('after check-in')
    first=page.locator('[data-type=air] .rateRow').first
    expect(first.locator('.scheduleLine b')).to_have_text(['Departure','Return','Flight'])
    expect(first.locator('.scheduleLine span')).to_have_text(['Nov 6 · 09:00 → 13:00','Nov 13 · time pending','1 stop'])
    expect(first.locator('em')).to_contain_text('Nov 7, 2027')
    assert first.locator('.scheduleLine b').first.evaluate("e=>Number(getComputedStyle(e).fontWeight)>=700")
    assert first.locator('.scheduleLine span').first.evaluate("e=>e.clientHeight<=Math.ceil(parseFloat(getComputedStyle(e).lineHeight))")
    page.locator('[data-filter=direct]').check()
    expect(page.locator('#rateTotal')).to_contain_text('2,520')
    page.route("**/api/returns",lambda r:r.fulfill(json=dict(calls=3,rows=[dict(title="Flight home",origin="NAS",arrival="JFK",depart="2027-11-13 13:00",land="2027-11-13 17:00",total=985)])))
    button("Check return flights · up to 1 search")
    expect(page.locator("#returnTimes")).to_contain_text("2027-11-13 13:00")
    expect(page.locator("#returnTimes .scheduleLine b")).to_have_text(["Return","Arrival","Round trip"])
    page.locator('[name=pickReturn]').check()
    expect(page.locator('#rateTotal')).to_contain_text('2,585')
    expect(page.locator('[name=pickair]:checked').locator('..')).to_contain_text('Nov 13 · 13:00 → 17:00')
    button('Draft package from selection')
    expect(page.locator('[data-op=package] [name=air]')).to_have_value('985')
    expect(page.locator('[data-op=package] [name=description]')).to_have_value(re.compile('Flight home'))
    inquiry('Rates')
    page.locator('[data-filter=hotel]').fill('no match')
    expect(page.locator('[data-act=combineRates]')).to_be_disabled()
    page.locator('[data-filter=hotel]').fill('')
    page.locator('[data-filter=direct]').uncheck()
    page.locator('[data-filter=airport]').select_option('EWR')
    inquiry('Brief')
    inquiry('Rates')
    expect(page.locator('#rateTotal')).to_contain_text('2,400')
    assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
    inquiry('Packages')
    pkg=page.locator('[data-op=package]')
    expect(pkg.locator('[name=stay]')).to_have_value('1600')
    expect(pkg.locator('[name=verified]')).not_to_be_checked()
    expect(pkg.locator('[name=ground]')).to_have_value('260')
    expect(pkg.locator('[name=food]')).to_have_value('1820')
    expect(pkg.locator('[name=tax]')).to_have_value('')
    expect(pkg.locator('output')).to_contain_text('5,460')
    page.locator('#useAllowance').uncheck()
    pkg.locator('[name=credit]').fill('100')
    inquiry('Rates')
    inquiry('Packages')
    expect(pkg.locator('[name=credit]')).to_have_value('100')
    expect(pkg.locator('output')).to_contain_text('2,300')
    pkg.locator('[name=verified]').check()
    button('Save private package')
    button('Track price')
    button('Use in proposal')
    expect(page.locator('[data-op=quote] [name=total]')).to_have_value('2300.00')
    enter('expires',str(date.today()+timedelta(days=2)))
    enter('details','Family resort')
    page.get_by_role('button',name='Draft follow-up').click()
    expect(page.locator('[data-op=message] textarea')).to_have_value(re.compile(r'.+'))
    button('Publish proposal')
    page.get_by_text('Download PDF').wait_for()
    button('Settings')
    page.get_by_text('Public homepage').wait_for()
    button('Status')
    page.get_by_text('Service status').wait_for()
    button('Advisor')
    button('Open traveler demo')
    page.locator('[data-act=trip]').last.click()
    expect(page.get_by_text("$2,300",exact=False)).to_have_count(0)
    expect(page.get_by_text('Private test provider',exact=False)).to_have_count(0)
    button('Accept proposal')
    page.get_by_text('Example Family · Accepted').wait_for()
    button('Account')
    button('Open advisor demo')
    page.locator('[data-act=trip]').last.click()
    button('Record reservation')
    reservation=page.locator('[data-op=booking]')
    expect(reservation).to_be_visible()
    reservation.locator('[name=status]').select_option('Booked')
    reservation.locator('[name=confirmation]').fill('DEMO-ABC')
    reservation.locator('[name=notes]').fill('Internal handoff only')
    button('Draft daily itinerary')
    expect(reservation.locator('[name=itinerary]')).to_have_value(re.compile('Arrival and check-in'))
    button('Update reservation')
    expect(page.locator('.deskBudget')).to_contain_text('Booked')
    button('Advisor')
    button('Open traveler demo')
    page.locator('[data-act=trip]').last.click()
    expect(page.locator('main')).to_contain_text('DEMO-ABC')
    expect(page.locator('main')).not_to_contain_text('Internal handoff only')
    expect(page.locator('main')).not_to_contain_text('$2,300')
    assert not errors,errors
    assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
    page.close()


def verify_screen(browser,width):
    page=browser.new_page(viewport=dict(width=width,height=850),service_workers='block')
    page.set_default_timeout(5000)
    page.route('**/*',lambda r:r.continue_() if r.request.url.startswith('http://127.0.0.1:8477/') else r.abort())
    def state(route):
        res=route.fetch()
        route.fulfill(response=res,json=dict(res.json(),verifyMs=126000))
    page.route('**/api/state',state)
    page.route('**/api/verify',lambda r:r.fulfill(status=403,json=dict(detail='Agent verification required')))
    page.clock.install()
    page.goto('http://127.0.0.1:8477/#verify')
    expect(page.get_by_role('timer')).to_have_text(re.compile('2:0[0-6]'))
    assert page.locator('.verifyCard').bounding_box()['width']<=810
    assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
    code=page.get_by_label('Authenticator code',exact=True)
    code.fill('012 345')
    expect(code).to_have_value('012345')
    page.get_by_role('button',name='Verify & continue').click()
    expect(page.locator('#otpError')).to_contain_text('latest code')
    page.clock.fast_forward(127000)
    expect(page.get_by_role('heading',name='Sign-in expired')).to_be_visible()
    expect(code).to_have_count(0)
    expect(page.get_by_role('link',name='Restart Google sign-in')).to_have_attribute('href','/api/google')
    page.close()


def suite(width):
    with tempfile.TemporaryDirectory() as folder:
        env=dict(os.environ,MODE='demo',DATA_DIR=folder,DATABASE_URL='',ORIGIN='',MODEL_URL='',RESEARCH_CONTACT='',SERPAPI_KEY='')
        server=subprocess.Popen([sys.executable,'-c',"import sys;sys.path.insert(0,'tests');import offline,uvicorn;uvicorn.run('app:app',port=8477)"],env=env)
        try:
            for _ in range(50):
                try:
                    urllib.request.urlopen('http://127.0.0.1:8477/',timeout=1)
                    break
                except OSError:
                    time.sleep(.2)
            with sync_playwright() as p:
                browser=p.chromium.launch()
                run(browser,width)
                run(browser,width,check_range=True)
                verify_screen(browser,width)
                browser.close()
        finally:
            server.terminate()
            server.wait()


if __name__=='__main__':
    for width in (1366,390):
        suite(width)
