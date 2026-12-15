"""South Carolina: SCDES Office of Environmental Laboratory Certification, Commercial Environmental Laboratory Mapping
(CELMapp, https://gis.des.sc.gov/commerciallabs/). The app (app.js) reads two layers of the public map service
https://gis.des.sc.gov/gisserver/rest/services/lwm/CLabs/MapServer: layer 1 CLabs_Facilities (91 labs: permit number,
name, address, phone, programs, IsActive) and layer 2 CLabs_Details (15,856 certification rows: ProgramType SDW/CWA/SHW,
Category, Parameter, Method; LastRefreshDate 2026-11-12 04:05 UTC = 2026-11-11 CST). Both were read on 2026-12-14
with plain read-only query requests (layer 2 paged by resultOffset, 2,000 rows per page); identical to the 2026-12-10
pull. Raw files + md5s in SRC_DIR (not committed): fac.json, details-all.json, celm.html (SCDES CELMapp page),
testing.html (SCDES Well Water Quality Testing Services), pfas.html (SCDES PFAS page), app.js, plist.pdf.
Only labs with Safe Drinking Water Act (SDW) certifications are listed. The PermitName field (a contact person) is not published.
Replaces the thin stateGuides 'south-carolina' entry (2026-11-02), which said the list was an interactive search.

Groups (ours, explained on the page): main = SCDES's own residential well testing service + SC labs certified for SDW
total coliform/E. coli; limited = SC labs with SDW certifications but no coliform/E. coli; outofstate = labs outside SC."""
import os, sys, re, html, json
from collections import defaultdict, Counter
sys.path.insert(0, os.path.dirname(__file__))
import more_lib
from more_lib import write_state, clean_phone

SRC_DIR = os.environ.get('SRC_DIR', '/workspace/src-sc-labs')
V = '2026-12-14'
more_lib.V = V
APP = 'https://gis.des.sc.gov/commerciallabs/'
CELM = 'https://des.sc.gov/programs/bureau-regional-laboratory-services/environmental-laboratory-certification/commercial-environmental-laboratory-mapping-celmapp'
TEST = 'https://www.des.sc.gov/programs/bureau-water/residential-wells/well-water-quality-testing-services'
PFAS = 'https://des.sc.gov/programs/bureau-water/and-polyfluoroalkyl-substances-pfas'
OFFICES = 'https://des.sc.gov/about-scdes/locations/scdes-local-offices'
PLIST = 'https://des.sc.gov/sites/des/files/Documents/BRLS/LabCert/ParameterListByCategory.pdf'
SN = 'SCDES CELMapp (Commercial Environmental Laboratory Mapping): certified commercial labs and their Safe Drinking Water Act certifications'
SD = 'certification details last refreshed November 11, 2026 (per the map service); queried 2026-12-14'

def page_text(fn):
    t = open(os.path.join(SRC_DIR, fn), errors='ignore').read()
    t = re.sub(r'(?s)<(script|style)[^>]*>.*?</\1>', '', t)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', t)))

tt = page_text('testing.html')
for want in ['The SCDES laboratory will not be accepting metals and mineral samples from June 1, 2026 to Jan. 31, 2027',
             'SCDES accepts samples on Mondays, Tuesdays, and Wednesdays', 'Coliform Bacteria Test - $20 Per Test',
             'Metals and Minerals Analysis - $50 Per Test', 'two to three weeks', 'eight to twelve weeks',
             'Alkalinity, Calcium, Chloride, Copper, Hardness, Iron, Lead, Magnesium, Manganese, Nitrate/Nitrite, pH, and Zinc',
             'each for a $25 fee', 'Individuals over the age of 65 or those who are on public assistance',
             'may have their first coliform bacteria test at no extra charge', 'IT IS RECOMMENDED THAT THESE TESTS ARE NOT USED FOR REAL-ESTATE TRANSACTIONS',
             'from June 1st to November 30th, 2026 with a tentative restart date of December 1st, 2026', '1-888-761-5989',
             'Do not pay for the analysis when you drop off your sample']:
    assert want in tt, want
ct = page_text('celm.html')
for want in ['Listings found with CELMapp are general and do not specify parameters, methods, or analytes', 'labcerthelp@des.sc.gov']:
    assert want in ct, want
assert 'you can apply to have your well tested for PFAS free of charge' in page_text('pfas.html')
assert 'lwm/CLabs/MapServer/1' in open(os.path.join(SRC_DIR, 'app.js')).read()

fac = {x['attributes']['USER_PrmtPrmtNum']: x['attributes'] for x in json.load(open(os.path.join(SRC_DIR, 'fac.json')))['features']}
rows = json.load(open(os.path.join(SRC_DIR, 'details-all.json')))
assert len(fac) == 91 and len(rows) == 15856, (len(fac), len(rows))
assert {r['LastRefreshDate'] for r in rows} == {1794456305974}
sdw = defaultdict(list)
for r in rows:
    if r['ProgramType'] != 'SDW': continue
    if '(Inactive)' in (r['Parameter'] or '') + (r['Method'] or ''): continue   # 12 SDW rows marked inactive are dropped
    sdw[r['PrmtPrmtNum']].append(r)
assert len(sdw) == 50 and all(k in fac and fac[k]['IsActive'] == 1 for k in sdw)

def pname(p):
    return re.sub(r'\s*\(SDWA,.*$', '', p).strip()

PRETTY = {'HYDROGEN-ION CONC.  (PH)': 'pH', 'TOTAL COLIFORM/E.COLI': 'Total coliform/E. coli', 'TOTAL COLIFORM/E.COLI(MPN)': 'Total coliform/E. coli (MPN)',
          'RESIDUE, FILTERABLE (TDS)': 'Total dissolved solids', 'E. COLI CONFIRMATION': 'E. coli confirmation'}
def pretty(n):
    return PRETTY.get(n) or (n if re.match(r'\d', n) else n[:1] + n[1:].lower())

def has(names, *keys):
    return any(any(k in n for k in keys) for n in names)

def chips(ps):
    names = {pname(p['Parameter']) for p in ps}
    cats = Counter(p['Category'] for p in ps)
    out = []
    for lab, keys in [('Total coliform / E. coli', ('TOTAL COLIFORM/E.COLI',)), ('Nitrate', ('NITRATE',)), ('Nitrite', ('NITRITE',)),
                      ('Arsenic', ('ARSENIC',)), ('Lead', ('LEAD',)), ('Copper', ('COPPER',)), ('Iron', ('IRON',)), ('Manganese', ('MANGANESE',)),
                      ('Sodium', ('SODIUM',)), ('Fluoride', ('FLUORIDE',)), ('pH', ('(PH)',)), ('Total dissolved solids', ('(TDS)',)),
                      ('Uranium', ('URANIUM',)), ('Gross alpha', ('GROSS ALPHA',)), ('Radium', ('RADIUM',))]:
        if has(names, *keys): out.append(lab)
    for cat, lab in [('Volatiles (VOCs)', 'VOCs'), ('Synthetic Organic Chemicals (SOCs)', 'Pesticides/SOCs'),
                     ('Per - and Polyfluoroalkyl Substances (PFAS)', 'PFAS')]:
        n = len({pname(p['Parameter']) for p in ps if p['Category'] == cat})
        if n: out.append('%s (%d listed)' % (lab, n))
    return out, names

KEEP = {'LLC', 'SC', 'NC', 'GEL', 'EA', 'JG', 'L&L', 'FMU', 'US', 'EMSL', 'SGS', 'K&W', 'NW', 'NE', 'SE', 'N', 'W', 'E', 'S', 'STE', 'II', 'B'}
SMALL = {'and', 'of', 'the', 'for'}
def title(s):
    if not s.isupper(): return s
    out = []
    for w in s.split(' '):
        core = w.strip(',.-()')
        if core in KEEP and core not in ('STE', 'N', 'W', 'E', 'S', 'B'): out.append(w)
        elif core.lower() in SMALL and out: out.append(w.lower())
        else: out.append('-'.join(p[:1].upper() + p[1:].lower() for p in w.split('-')))
    s = ' '.join(out)
    s = s.replace('Sc-', 'SC-')
    s = re.sub(r'\bMc([a-z])', lambda m: 'Mc' + m.group(1).upper(), s)
    s = re.sub(r'\b(\d+)([a-z])\b', lambda m: m.group(1) + m.group(2).upper(), s)
    return s.replace('Ste ', 'Ste ').replace(' Llc', ' LLC').replace(' Inc', ' Inc')

def fmt_addr(a):
    parts = [p.strip() for p in a.split(',')]
    assert len(parts) == 4, a
    street, city, st, z = parts
    z = re.sub(r'^(\d{5})-?(\d{4})$', r'\1-\2', z)
    return '%s, %s, %s %s' % (title(street) if street.isupper() else street, title(city) if city.isupper() else city.title(), st, z), (title(city) if city.isupper() else city.title()), st

labs = []
labs.append(dict(
    name='SCDES residential well testing (kits from an SCDES regional office or health department)',
    address='Sample kits from SCDES regional offices or health departments (see the local offices link below); SCDES headquarters 2600 Bull St., Columbia, SC 29201',
    city='Columbia', phone='(888) 761-5989', website=TEST,
    detail='Not on CELMapp, which lists commercial labs only. SCDES says a well owner "can obtain a sample kit from their local" SCDES Regional Office or Health Department, and that SCDES accepts samples on Mondays, Tuesdays, and Wednesdays. Do not pay at drop-off; the invoice comes with the results.',
    note='Coliform bacteria test $20 (total coliform; if positive, the same sample is tested for E. coli; results by mail in two to three weeks). Metals and minerals $50 (alkalinity, calcium, chloride, copper, hardness, iron, lead, magnesium, manganese, nitrate/nitrite, pH and zinc; results in eight to twelve weeks); fluoride, sodium, TDS and other inorganics $25 each. The page banner says the SCDES lab "will not be accepting metals and mineral samples from June 1, 2026 to Jan. 31, 2027" with a tentative Feb. 1 restart (a lower section still says Nov. 30 / Dec. 1, 2026). Free once a year: one coliform test and one metals and minerals analysis for people over 65 or on public assistance (bring a driver\'s license or proof of assistance); a new well\'s first coliform test is free for owners who applied for a well permit. SCDES recommends these tests not be used for real-estate transactions and does not test VOCs, herbicides, pesticides or other synthetic organics (use a commercial lab). Toll-free private well line 1-888-761-5989. PFAS: SCDES says "If you have a private drinking water well, you can apply to have your well tested for PFAS free of charge"; SCDES staff or contractors sample, and owners of wells with PFAS detected may be eligible for filtration or funding to connect to public water.',
    group='main', source_name='SCDES: Well Water Quality Testing Services', source_url=TEST,
    source_date='live page, no date printed; read 2026-12-14', source_url_2=PFAS,
    source_name_2='SCDES PFAS page (free private well PFAS testing by application)', last_verified=V))

counts = Counter()
for k, ps in sdw.items():
    f = fac[k]
    addr, city, st = fmt_addr(f['USER_SiteAddr'])
    c, names = chips(ps)
    bact = any('TOTAL COLIFORM/E.COLI' in n for n in names)
    grp = 'outofstate' if st != 'SC' else ('main' if bact else 'limited')
    counts[grp] += 1
    cats = sorted({p['Category'] for p in ps})
    det = 'SCDES lab certification permit %s; %d Safe Drinking Water Act parameter%s in %d categor%s.' % (
        k, len(names), '' if len(names) == 1 else 's', len(cats), 'y' if len(cats) == 1 else 'ies')
    if len(names) <= 6:
        det += ' Full SDW list: %s.' % '; '.join(sorted(pretty(n) for n in names))
    if not bact: det += ' Not certified in South Carolina for drinking-water total coliform/E. coli.'
    other = [p for p in (f['USER_Program'] or '').split(', ') if p != 'Safe Drinking Water']
    if other: det += ' Also certified under: %s.' % ', '.join(other)
    labs.append(dict(name=title(f['USER_SiteName']), address=addr, city=city, phone=clean_phone(f['USER_Phone_']),
        accredited_for=c, detail=det, group=grp, source_name=SN, source_url=CELM, source_date=SD,
        source_url_2=APP, source_name_2='the CELMapp application', last_verified=V))

nc = Counter(l['name'] for l in labs)
for l in labs:
    if nc[l['name']] > 1: l['name'] += ' (permit %s)' % re.search(r'permit (\d+)', l['detail']).group(1)
order = {'main': 0, 'limited': 1, 'outofstate': 2}
labs = [labs[0]] + sorted(labs[1:], key=lambda l: (order[l['group']], l['name'].lower()))
print(counts)
nmain, nlim, noos = counts['main'], counts['limited'], counts['outofstate']
assert (nmain, nlim, noos) == (17, 10, 23), counts
nbact_oos = sum(1 for l in labs if l['group'] == 'outofstate' and 'Total coliform / E. coli' in l['accredited_for'])

write_state('south-carolina', 'South Carolina', 'SC', labs,
    {'name': 'SCDES CELMapp: certified commercial environmental laboratories (Safe Drinking Water Act certifications)', 'page_url': CELM,
     'program_url': TEST, 'report_date': 'map service details last refreshed November 11, 2026; queried December 14, 2026'},
    {
     'title': 'South Carolina well water testing: SCDES $20 bacteria test, plus %d SC labs certified for coliform and E. coli (Dec 2026)' % nmain,
     'description': 'Where South Carolina well owners can get water tested: SCDES\'s own $20 coliform test (metals paused until at least Feb. 2027), free PFAS testing, and all %d commercial labs SCDES certifies for drinking water, with what each is certified to test (bacteria, nitrate, lead, arsenic, radionuclides, PFAS). Checked December 14, 2026.' % (nmain + nlim + noos),
     'intro': [
      'South Carolina well owners have two routes. The first is the state: the South Carolina Department of Environmental Services (SCDES) sells sample kits through its regional offices and health departments, runs a $20 coliform bacteria test, and offers free PFAS testing for private wells by application. Its $50 metals and minerals test is paused: the page banner says SCDES "will not be accepting metals and mineral samples from June 1, 2026 to Jan. 31, 2027," with a tentative Feb. 1 restart. SCDES also says it "DOES NOT REGULATE THE WATER QUALITY OF PRIVATE WELLS" and recommends its tests not be used for real-estate transactions.',
      'The second route is a commercial lab certified by SCDES. SCDES publishes these on its CELMapp map, which says its listings "are general and do not specify parameters, methods, or analytes." The app does show each lab\'s certified methods and parameters, and so does the public map service behind it. We read all 91 labs and all 15,856 certification rows from that service on December 14, 2026 (details last refreshed November 11, 2026, unchanged since our December 10 pull) and kept the %d labs with Safe Drinking Water Act certifications: %d in South Carolina certified for total coliform/E. coli, %d in South Carolina without bacteria certification, and %d out of state.' % (nmain + nlim + noos, nmain, nlim, noos),
      'For chemicals SCDES does not test (volatile organic chemicals, herbicides, pesticides and other synthetic organics), SCDES\'s testing page says to contact a commercial laboratory. To check whether a lab holds certification for a specific method or analyte, CELMapp\'s page says to email labcerthelp@des.sc.gov or ask the lab directly.',
     ],
     'caveats': [
      'Certification on CELMapp is for regulatory compliance testing. It does not say whether a lab accepts samples from homeowners, what it charges, or how fast it reports. Call first and ask whether it tests private wells and is SCDES-certified for each test you need.',
      'The grouping is ours. "Main" is SCDES\'s own service plus South Carolina labs certified for Safe Drinking Water Act total coliform/E. coli. Labs with drinking-water certifications but no coliform/E. coli are shown separately, and out-of-state labs last. The 41 labs with only Clean Water Act or hazardous-waste certifications are left out.',
      'Chips show selected drinking-water parameters as named in the certification rows (VOC, pesticide and PFAS counts are how many of those compounds the lab is certified for). The full parameter list by category is SCDES\'s Parameter List by Category PDF (dated 07/18/2024).',
      'Names, addresses and phones are copied from the map service (names in title case where the source is all capitals). Two labs have no phone in the source. We did not check lab websites, so none are linked, and no prices are shown except SCDES\'s own.',
     ],
     'main_heading': 'SCDES and South Carolina labs certified for coliform and E. coli',
     'limited_heading': 'South Carolina labs with drinking-water certification but not for coliform/E. coli',
     'limited_note': 'These labs hold SCDES Safe Drinking Water Act certifications for chemistry only (for example pH, chlorine, minerals, metals, radiochemistry or PFAS). Useful only for those specific tests.',
     'oos_heading': 'Out-of-state labs certified by South Carolina',
     'oos_note': ['These %d labs outside South Carolina hold SCDES drinking-water certifications, mostly for chemistry (metals, VOCs, pesticides, PFAS, radiochemistry); %d of them are also certified for total coliform/E. coli. Bacteria samples must reach a lab quickly, so for coliform an in-state lab or SCDES is usually more practical. For chemistry, ask the lab about shipping kits.' % (noos, nbact_oos)],
     'chips_label': 'SCDES drinking-water certifications (selected):',
     'resources': [
      {'label': 'SCDES: Well Water Quality Testing Services (kits, fees, free tests for over-65 and public assistance, metals pause)', 'url': TEST},
      {'label': 'SCDES: Commercial Environmental Laboratory Mapping (CELMapp) page', 'url': CELM},
      {'label': 'SCDES: CELMapp application (filter by Drinking Water + Microbiology or Trace Metals)', 'url': APP},
      {'label': 'SCDES: Parameter List by Category (PDF, 07/18/2024)', 'url': PLIST},
      {'label': 'SCDES: PFAS page (free PFAS testing for private wells, application link)', 'url': PFAS},
      {'label': 'SCDES: Local and regional offices (where to get sample kits)', 'url': OFFICES},
      {'label': 'Our guide: South Carolina private wells after a flood or hurricane (SCDES steps, one-gallon bleach method, $20 SCDES bacteria kits, regional offices by county, certified labs)', 'url': '/guides/south-carolina-private-well-after-flood-or-hurricane/'},
     ],
    })

gp = os.path.join(os.path.dirname(__file__), '..', 'src/_data/stateGuides.json')
g = json.load(open(gp))
if g.pop('south-carolina', None) is not None:
    with open(gp, 'w') as f:
        json.dump(g, f, indent=2, ensure_ascii=False); f.write('\n')
    print('removed south-carolina from stateGuides.json')
