"""North Carolina: NC State Laboratory of Public Health (SLPH), Environmental Sciences - Laboratory Certification,
"Certified Laboratory" database (https://slphreporting.dph.ncdhhs.gov/Certification/CertifiedLaboratory.asp).
The search page's "View a list of all laboratories" link posts SubTopic=ShowDWLabs; LabType=Commercial gives the
"Certified Drinking Water Commerical Laboratories" list (89 labs on 2026-12-04) and LabType=HealthDept the
"Health Departments/Municipalities" list (151). Each lab's detail page (SubTopic=DisplayDWLab&LabNumber=n) prints
location, mailing address, phone and "the contaminants the laboratory is certified to test for", by category.
No page prints a revision date (live database). Queried 2026-12-04; raw HTML + md5s in SRC_DIR (not committed):
nc-all-comm.html, nc-all-muni.html, nc-coliform-comm.html (Coliform search, cross-check), detail/<labno>.html,
nc-oee-faqs.html (NCDHHS private well testing FAQs, Last Modified July 29, 2025), gs87-97.html (G.S. 87-97).
Replaces the thin stateGuides 'north-carolina' entry (2026-11-02), which said the list was an interactive search.

Groups (ours, explained on the page): main = State Lab + NC commercial labs certified for Coliform and E. coli;
public = county health department labs on the Health Departments/Municipalities list, plus Charlotte Water;
limited = NC commercial labs with no bacteria certification; outofstate = commercial labs outside NC.
Water-utility labs on the municipal list are not listed (they test their own systems)."""
import os, sys, re, html, json, hashlib
from collections import OrderedDict, Counter
sys.path.insert(0, os.path.dirname(__file__))
import more_lib
from more_lib import write_state, clean_phone

SRC_DIR = os.environ.get('SRC_DIR', '/workspace/src-2026-12-04')
V = '2026-12-04'
more_lib.V = V
DB = 'https://slphreporting.dph.ncdhhs.gov/Certification/CertifiedLaboratory.asp'
FAQ = 'https://epi.dph.ncdhhs.gov/oee/wellwater/faqs.html'
OEE = 'https://epi.dph.ncdhhs.gov/oee/programs/wellwater.html'
GS = 'https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_87/GS_87-97.html'
CERT = 'https://slph.dph.ncdhhs.gov/environmentalsciences/certification/default.asp'
SN_C = 'NC State Laboratory of Public Health: Certified Drinking Water Commercial Laboratories (live database, lab detail page)'
SN_H = 'NC State Laboratory of Public Health: Certified Drinking Water Health Departments/Municipalities (live database, lab detail page)'
SD = 'live database, no date printed; queried 2026-12-04'

def text(s):
    return html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', s))).strip()

def parse_list(fn):
    t = open(os.path.join(SRC_DIR, fn), errors='ignore').read()
    out = []
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', t, flags=re.S | re.I):
        m = re.search(r"labNameOnClick\('?(\d+)", tr)
        tds = [text(x) for x in re.findall(r'<td[^>]*>(.*?)</td>', tr, flags=re.S | re.I)]
        if m:
            assert tds[3] == m.group(1)
            out.append(dict(state=tds[0], city=tds[1], name=tds[2], no=tds[3], phone=tds[4]))
    return out

H = {'INORGANIC', 'MICROBIOLOGY', 'RADIOCHEMISTRY', 'SYNTHETIC ORGANIC (SOC)', 'VOLATILE ORGANIC (VOC)', 'PFAS'}
def parse_detail(no):
    t = open(os.path.join(SRC_DIR, 'detail', no + '.html'), errors='ignore').read()
    cells = [c for c in (text(x) for x in re.findall(r'<td[^>]*>(.*?)</td>', t, flags=re.S | re.I)) if c]
    i = cells.index('Lab Name:'); name = cells[i + 1]
    assert cells[cells.index('Lab Number:') + 1] == no
    i = cells.index('Location:'); k = cells.index('Phone:')
    a = cells[i + 1:k]   # [loc street, 'Mailing Address:', mail street, loc city, mail city]
    assert a[1] == 'Mailing Address:' and len(a) == 5, (no, a)
    s = t.find('Below lists')
    an = OrderedDict(); cur = None
    for cls, c in re.findall(r'<td(?: class="([^"]*)")?[^>]*>(.*?)</td>', t[s:], flags=re.S):
        c = text(c)
        if not c: continue
        if cls == 'sectionHeader': cur = c; an[cur] = []; continue
        if cur: an[cur].append(c)
    assert set(an) <= H, (no, list(an))
    return dict(name=name, location='%s, %s' % (a[0], a[3]), mailing='%s, %s' % (a[2], a[4]), phone=cells[k + 1], an=an)

def title(s):
    small = {'and', 'of', 'the', 'for', '&'}
    keep = {'LLC', 'NC', 'NSF', 'SGS', 'ALS', 'GEL', 'EMSL', 'RTI', 'TBL', 'JLA', 'EAS', 'AA', 'WNC', 'RTP', 'MA', 'MN', 'PA', 'WV', 'MI', 'FL', 'ESC', 'KY', 'R.O.', 'HPC', 'US', 'SE', 'NE', 'NW', 'SW', 'WTP'}
    out = []
    for w in s.split(' '):
        core = w.strip(',.-()')
        if core.upper() in keep and core.isupper(): out.append(w)
        elif core.lower() in small and out: out.append(w.lower())
        elif '-' in w or w.isupper() or w.islower(): out.append('-'.join((p[:1].upper() + p[1:].lower()) if (p.isupper() or p.islower()) else p for p in w.split('-')))
        else: out.append(w)
    return ' '.join(out).replace('Llc', 'LLC').replace(', Inc', ', Inc')

def addr_title(a):
    # 'STREET, CITY, ST 12345' -> title case, keep state abbr and zip
    m = re.match(r'(.*), ([A-Z]{2}) (\d{5})-?(\d{4})?$', a)
    assert m, a
    z = m.group(3) + ('-' + m.group(4) if m.group(4) else '')
    return '%s, %s %s' % (title(m.group(1)), m.group(2), z)

CH = [('Coliform', lambda n: n == 'Coliform'), ('E. coli', lambda n: n == 'E. coli'), ('Nitrate', lambda n: n == 'Nitrate'),
      ('Nitrite', lambda n: n == 'Nitrite'), ('Arsenic', lambda n: n == 'Arsenic'), ('Lead', lambda n: n == 'Lead'),
      ('Copper', lambda n: n == 'Copper'), ('Manganese', lambda n: n == 'Manganese'), ('Iron', lambda n: n == 'Iron'),
      ('Fluoride', lambda n: n == 'Fluoride'), ('Uranium', lambda n: n == 'Uranium'),
      ('Gross alpha', lambda n: 'alpha' in n.lower()), ('Radium', lambda n: 'radium' in n.lower())]
def chips(an):
    flat = [x for v in an.values() for x in v]
    out = [lab for lab, f in CH if any(f(n) for n in flat)]
    if an.get('VOLATILE ORGANIC (VOC)'): out.append('VOCs (%d listed)' % len(an['VOLATILE ORGANIC (VOC)']))
    if an.get('SYNTHETIC ORGANIC (SOC)'): out.append('Pesticides/SOCs (%d listed)' % len(an['SYNTHETIC ORGANIC (SOC)']))
    if an.get('PFAS'): out.append('PFAS (%d listed)' % len(an['PFAS']))
    return out, len(flat)

def has_bact(an):
    m = an.get('MICROBIOLOGY', [])
    return 'Coliform' in m and 'E. coli' in m

for f, want in [('nc-oee-faqs.html', 'within 30 days of the well completion'), ('nc-oee-faqs.html', 'July 29, 2025'),
                ('nc-oee-faqs.html', 'Every Two Years'), ('gs87-97.html', 'arsenic, barium, cadmium, chromium, copper, fluoride, lead, iron, magnesium, manganese, mercury, nitrates, nitrites, selenium, silver, sodium, zinc, pH, and bacterial indicators'),
                ('nc-all-comm.html', 'Certified Drinking Water Commerical Laboratories'), ('nc-all-muni.html', 'Certified Drinking Water Health Departments/Municipalities')]:
    assert want in html.unescape(re.sub(r'\s+', ' ', open(os.path.join(SRC_DIR, f), errors='ignore').read())), (f, want)

comm = parse_list('nc-all-comm.html'); muni = parse_list('nc-all-muni.html')
assert len(comm) == 89 and len(muni) == 151, (len(comm), len(muni))
colsearch = {r['no'] for r in parse_list('nc-coliform-comm.html')}

labs = []
# State lab first
d = parse_detail('37501'); assert d['name'] == 'NC STATE LAB OF PUBLIC HEALTH'
c, n = chips(d['an'])
labs.append(dict(name='NC State Laboratory of Public Health (through your county health department)', address=addr_title(d['location']),
    city='Raleigh', phone=clean_phone(d['phone']), accredited_for=c,
    detail='Lab No. 37501 on SLPH\'s Health Departments/Municipalities list; certified for %d drinking-water contaminants in total.' % n,
    note='NCDHHS says private well water "can be tested via the North Carolina State Laboratory (through your local health deparment) or a state-certified commerical lab," and that new wells tested by the State Lab are scheduled through the local health department. NCDHHS says to contact your local health department to schedule a test through the State Lab; ask your county Environmental Health program about bottles, fees and drop-off. NCDHHS says fees vary by county; none are listed here.',
    group='main', website=FAQ, source_name=SN_H, source_url=DB, source_date=SD, source_url_2=FAQ,
    source_name_2='NCDHHS Private Well Water Testing FAQs (last modified July 29, 2025)', last_verified=V))

for r in comm:
    d = parse_detail(r['no'])
    assert d['name'] == r['name'], (r, d['name'])
    c, n = chips(d['an'])
    bact = has_bact(d['an'])
    assert bact == (r['no'] in colsearch) or not bact, r  # every lab with Coliform appears in the Coliform search
    if r['state'] != 'NC': grp = 'outofstate'
    elif r['no'] == '37417': grp = 'public'
    elif bact: grp = 'main'
    else: grp = 'limited'
    det = 'NC SLPH Lab No. %s; certified for %d drinking-water contaminant%s in total.' % (r['no'], n, '' if n == 1 else 's')
    if d['mailing'] != d['location']: det += ' Mailing address: %s.' % addr_title(d['mailing'])
    if n <= 6: det += ' Full certified list: %s.' % '; '.join(x for v in d['an'].values() for x in v)
    if not bact: det += ' Not certified in North Carolina for coliform bacteria.'
    if grp == 'public': det += ' Charlotte Water is the City of Charlotte\'s utility; the list does not say it takes homeowner samples.'
    labs.append(dict(name=title(r['name']), address=addr_title(d['location']), city=title(r['city']), phone=clean_phone(r['phone']),
        accredited_for=c, detail=det, group=grp, source_name=SN_C, source_url=DB, source_date=SD, last_verified=V))
# every Coliform-search hit has Coliform in its detail page
assert colsearch <= {r['no'] for r in comm}

for r in muni:
    if r['no'] == '37501' or 'HEALTH' not in r['name'] or 'FORT BRAGG' in r['name']: continue
    d = parse_detail(r['no']); assert d['name'] == r['name']
    c, n = chips(d['an'])
    det = 'NC SLPH Lab No. %s (Health Departments/Municipalities list); certified for %d drinking-water contaminant%s.' % (r['no'], n, '' if n == 1 else 's')
    if d['mailing'] != d['location']: det += ' Mailing address: %s.' % addr_title(d['mailing'])
    labs.append(dict(name=title(r['name']), address=addr_title(d['location']), city=title(r['city']), phone=clean_phone(r['phone']),
        accredited_for=c, detail=det, group='public', source_name=SN_H, source_url=DB, source_date=SD, last_verified=V))

cnt = Counter(l['group'] for l in labs)
print(cnt)
nmain = cnt['main']; npub = cnt['public']; nlim = cnt['limited']; noos = cnt['outofstate']
ncomm_nc = sum(1 for r in comm if r['state'] == 'NC')

write_state('north-carolina', 'North Carolina', 'NC', labs,
    {'name': 'NC State Laboratory of Public Health: Certified Drinking Water Laboratories (commercial and health department lists)', 'page_url': DB,
     'program_url': FAQ, 'report_date': 'live state database, no date printed; queried December 4, 2026'},
    {
     'title': 'North Carolina well water testing: %d state-certified labs for bacteria, plus county health department labs (Dec 2026)' % nmain,
     'description': 'Every lab on North Carolina\'s certified drinking-water lab lists that a well owner might use: %d NC labs certified for coliform and E. coli, %d county health department labs, and what each is certified to test (arsenic, nitrate, lead, uranium, PFAS). Checked December 4, 2026.' % (nmain, npub - 1),
     'intro': [
      'North Carolina has two routes for testing a private well. NCDHHS says well water "can be tested via the North Carolina State Laboratory (through your local health deparment) or a state-certified commerical lab," and that "specific procedures, fees and ordinances may vary from county to county." Start with your county health department\'s Environmental Health program: it can tell you what the State Lab test costs in your county and how to get bottles.',
      'The labs below come from the State Laboratory of Public Health (SLPH) certification database. SLPH certifies labs to test drinking water "for compliance" (public water systems), test by test. We pulled its full commercial list (%d labs, %d of them in North Carolina) and its health department/municipal list (151 labs) on December 4, 2026, then opened every lab\'s detail page to copy its address and the contaminants it is certified for. The database prints no revision date.' % (len(comm), ncomm_nc),
      'What to test and when, per NCDHHS: total and fecal coliform bacteria every year; heavy metals, nitrate, nitrite, lead and copper every two years; pesticides and VOCs every five years (yearly if a pesticide is used nearby). Test after repairs, flooding, or a change in taste, color or odor, and test for nitrate if someone is pregnant or there is an infant at home. NCDHHS says many North Carolina wells have "too much lead, arsenic, iron, manganese, low pH, and harmful bacteria."',
      'New wells: under G.S. 87-97(h), within 30 days after the certificate of completion, the county health department must test (or make sure a certified lab tests) a new well for arsenic, barium, cadmium, chromium, copper, fluoride, lead, iron, magnesium, manganese, mercury, nitrates, nitrites, selenium, silver, sodium, zinc, pH and bacterial indicators. Each county keeps a registry of permitted wells with their test results, searchable by address.',
     ],
     'caveats': [
      'Certification here is for drinking-water compliance testing. The SLPH lists do not say whether a lab accepts samples from homeowners, its prices, or its turnaround. Call first and ask whether it tests private wells and is certified in North Carolina for each test you need.',
      'The grouping is ours. "Main" is the State Lab plus North Carolina commercial labs whose SLPH detail page lists both Coliform and E. coli. County health department labs (from the Health Departments/Municipalities list) are shown separately: some test samples for their own county\'s well program; the list does not say which. Water-utility labs on that list (city and county water plants) and the Fort Bragg Army lab are left out.',
      'Chips show selected contaminants as printed on each lab\'s detail page (VOC, pesticide and PFAS counts are how many of those compounds the lab is certified for). Full lists are on SLPH\'s site. Several labs are certified only for bacteria, or only for PFAS or asbestos.',
      'Names, addresses and phones are copied from SLPH (shown in title case). We did not check lab websites, so none are linked. No prices are shown; SLPH does not publish them and we did not collect county State Lab fees.',
     ],
     'main_heading': 'State Lab and North Carolina labs certified for coliform and E. coli',
     'public_heading': 'County health department labs and Charlotte Water on the SLPH lists',
     'public_note': 'These labs are run by county health departments (and one city utility). Your county Environmental Health program is the place to ask about well testing; the list does not say whether a lab takes outside samples.',
     'limited_heading': 'North Carolina commercial labs not certified for bacteria',
     'limited_note': 'On SLPH\'s commercial list but with no coliform certification: PFAS, asbestos, metals or other specialty work. Useful only for those specific tests.',
     'oos_heading': 'Out-of-state labs certified by North Carolina',
     'oos_note': ['These %d commercial labs outside North Carolina hold NC drinking-water certification, mostly for chemistry (metals, VOCs, pesticides, PFAS, radiochemistry). Bacteria samples must reach a lab quickly, so for coliform use an in-state lab. For chemistry, ask the lab about shipping kits.' % noos],
     'chips_label': 'Certified by NC SLPH for (selected):',
     'resources': [
      {'label': 'NC SLPH: Certified drinking water laboratory search (pick contaminants, or view all labs)', 'url': DB},
      {'label': 'NCDHHS: Private Well Water Testing FAQs (when and what to test)', 'url': FAQ},
      {'label': 'NCDHHS: Private Wells program page (results tool, fact sheets, flood guidance)', 'url': OEE},
      {'label': 'Our guide: North Carolina private wells after a flood or hurricane (NCDHHS bleach table, State Lab sample schedule, free storm test kits)', 'url': '/guides/north-carolina-private-well-after-flood-or-hurricane/'},
      {'label': 'Our guide: Arsenic and manganese in North Carolina well water (100-county table, standards, labs certified for both)', 'url': '/guides/north-carolina-arsenic-manganese-private-wells/'},
      {'label': 'Our guide: Lead, uranium and radionuclides in North Carolina well water (100-county lead table, standards, labs certified for lead, uranium and the radionuclide screen)', 'url': '/guides/north-carolina-lead-uranium-radionuclides-private-wells/'},
      {'label': 'NC SLPH: Environmental Sciences laboratory certification', 'url': CERT},
      {'label': 'N.C. General Statutes 87-97: well permits and new-well testing', 'url': GS},
     ],
    })

# drop the thin state-guide entry now that NC has a full listing
gp = os.path.join(os.path.dirname(__file__), '..', 'src/_data/stateGuides.json')
g = json.load(open(gp))
if g.pop('north-carolina', None) is not None:
    with open(gp, 'w') as f:
        json.dump(g, f, indent=2, ensure_ascii=False); f.write('\n')
    print('removed north-carolina from stateGuides.json')
