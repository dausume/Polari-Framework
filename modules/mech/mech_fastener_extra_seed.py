"""
@module mech.mech_fastener_extra_seed

Screws, pins and small hardware the Milo V2.0 and the Voron 2.4 ask for and the generated catalogue (mech_catalog_seed) does not hold. Dustin 2027-01-01 (through isle): screws
come out of Polari's own data, not out of foreign CAD.

A NAME WITH 'iso' IS ONLY GIVEN WHERE THE STANDARD'S TABLE HOLDS THE SIZE. M3x40, M5x60, M5x65 and M5x100 cap screws, M3x6 countersunk, the 5x15 pin and the short
shoulder screw are sold under the standard's number, but the open tables end before them: they stand in families of their own, with head and thread from the table and
the length as the shop's. Measures of the rest are read from the maker's CAD and say so. What nobody states is not filled in.

Tables: FreeCAD Fasteners workbench at fddd07af (custom/upstream/fasteners-wb-fddd07a), read as data. CAD: MillenniumMachines/Milo-V2.0, 80bf5f44, GPL-3.0.
"""
import json

from mech.custom import catalog_import as C
from mech.mech_catalog_seed import SEED_PART_FAMILIES

PROV = 'mfe-1'
WB = 'https://github.com/shaise/FreeCAD_FastenersWB/blob/fddd07af422b7d3a69098b32333711c5eeae184c/FsData/'
MILO = 'https://github.com/MillenniumMachines/Milo-V2.0/blob/80bf5f4439b0e11f6d4bca8fe13f7c01899cd92b/'
SRC_MILO = 'milo-v2.0:Milo-V2-RC3.step'
VORON = 'https://github.com/VoronDesign/Voron-2/blob/fa5d851069ae1991f802d93587ac8d4c8b52a8b6/'
SRC_VORON = 'voron-2.4:Voron_2.4r2_Assembly.step'
BILL = 'https://github.com/Expatria-Technologies/bootstrap-bill-mill/tree/8701e089'
SRC_BILL = 'bill-bootstrap-mill:SolidWorks files'
_T = {f['name']: json.loads(f['dimension_table_json']) for f in SEED_PART_FAMILIES if f['name'] in ('iso4762', 'iso10642')}
#: ISO 2338 as in the table: diameter and chamfer; length range of each
PINS = {'3': dict(d=3, c=0.5), '6': dict(d=6, c=1.2), '5': dict(d=5, c=0.8)}
PIN_RANGE = {'3': [8, 30], '5': [10, 50], '6': [12, 60]}
#: ISO 7379, row M5: shoulder 6, head 10 x 4.5, hexagon 3; its shoulders begin at 10 long and its thread is 9.5: this one has 4 and 6
SHOULDER = dict(P=0.8, d1=6, d3=10, l3=4.5, SW=3, l1=4, l2=6, d=5)
BEYOND = 'Length outside the table (%s): sold under the number of the standard, no standard claimed. Head and thread as the table; how far the thread reaches is an assumption.'


def _own(rows):
    return [dict(r, provenance_id=PROV) for r in rows]


def _source(name, display, url, commit, path, sha, size, n, notes, spdx, licence_url, statement):
    return dict(name=name, display_name=display, url=url, commit=commit, path=path, sha256=sha, bytes=size, fetched='2027-01-01', rows_imported=n, rows_rejected_json='[]', is_prior=True, provenance_id=PROV, notes=notes,
                license_spdx=spdx, license_url=licence_url, license_statement=statement, verification_method='file')


def rows():
    """-> (sources, families, variants, features), to ride the catalogue's own seed entries"""
    F, V, X = [], [], []

    def family(name, display, archetype, standard, axes, table, lengths, src, mats, notes=''):
        F.append(C._family(name, display, 'fastener', archetype, standard, axes, '<size>x<length>', table, lengths, [], src, mats, notes=notes))

    def variant(name, fam, key, says, axes, dims, length, feats, notes=''):
        X.extend(feats)
        V.append(C._variant(name, fam, key, says, axes, dims, length, feats, notes=notes))

    def threaded(name, fam, std, size, length, row, form, head):
        part = length > row['b']
        t = row['b'] if part else length
        note = BEYOND % ('M3 up to 30' if (std, size) == ('ISO 4762', 'M3') else '%s up to %d' % (size, {'M5': 50, 'M6': 60}[size]) if std == 'ISO 4762' else 'M3 from 8')
        feats = [C._feature(name, 'thread', 'thread', '%sx%g' % (size, row['P']), 'male', (0, 0, -(length - t)), (0, 0, -1), t, {'pitch': row['P'], 'd': int(size[1:]), 'thread_length': t, 'L': length}, ('rz',),
                            basis='knob', notes='helical: tz is coupled to rz by the pitch; length of thread: b of the table, assumed'),
                 C._plane(name, 'head-seat', (0, 0, 0), (0, 0, -1), head)]
        variant(name, fam, size, '%sx%g %s, head as %s' % (size, length, form, std), {'thread': size, 'nominal_length': length, 'head_form': form, 'drive': 'hex socket', 'thread_extent': 'partial' if part else 'full'}, dict(row, d=int(size[1:]), L=length), length, feats, note)

    cap, csk = _T['iso4762'], _T['iso10642']
    family('cap-screw-long', 'Socket cap screw, longer than the ISO 4762 table', 'at-screw', '', ['thread', 'nominal_length', 'head_form', 'drive', 'thread_extent'], {k: cap[k] for k in ('M3', 'M5', 'M6')}, {'kind': 'as sold', 'series': [40, 50, 60, 65, 100, 120]}, 'fasteners-wb:iso4762def.csv', 'screw', BEYOND % 'M3 up to 30, M5 up to 50, M6 up to 60')
    for size, length in (('M3', 40), ('M3', 50), ('M5', 60), ('M5', 65), ('M5', 100), ('M6', 120)):
        threaded('cap-screw-long-%sx%d' % (size, length), 'cap-screw-long', 'ISO 4762', size, length, cap[size], 'cap', {'dk': cap[size]['dk_max'], 'k': cap[size]['k'], 'normal_z': -1})
    # the cable tube holder of Bill the Bootstrap Mill (mkw-3): inside the table, a size the catalogue had not drawn yet
    m10 = cap['M10']
    name = 'iso4762-M10x40'
    variant(name, 'iso4762', 'M10', 'M10x40 cap, head as ISO 4762', {'thread': 'M10', 'nominal_length': 40, 'head_form': 'cap', 'drive': 'hex socket', 'thread_extent': 'partial'}, dict(m10, d=10, L=40), 40,
            [C._feature(name, 'thread', 'thread', 'M10x%g' % m10['P'], 'male', (0, 0, -(40 - m10['b'])), (0, 0, -1), m10['b'], {'pitch': m10['P'], 'd': 10, 'thread_length': m10['b'], 'L': 40}, ('rz',), basis='knob', notes='helical: tz is coupled to rz by the pitch; length of thread: b of the table'),
             C._plane(name, 'head-seat', (0, 0, 0), (0, 0, -1), {'dk': m10['dk_max'], 'k': m10['k'], 'normal_z': -1})])
    family('flanged-screw-bill', 'Flanged screw of Bill the Bootstrap Mill', 'at-screw', '', ['thread', 'nominal_length'], {'M12': dict(d=12, head=28.8, k=7.2, P=-1)}, {'kind': 'as sold', 'series': [120]}, SRC_BILL, 'screw', 'Measured in the CAD of Bill the Bootstrap Mill by isle; no standard claimed.')
    name = 'flanged-M12x120'
    variant(name, 'flanged-screw-bill', 'M12', 'Flanged M12x120', {'thread': 'M12', 'nominal_length': 120}, dict(d=12, head=28.8, k=7.2, P=-1, L=120), 120,
            [C._feature(name, 'thread', 'thread', 'M12', 'male', (0, 0, 0), (0, 0, -1), -1, {'pitch': -1, 'd': 12, 'L': 120}, ('rz',), basis='measured', notes='pitch and length of thread not stated'), C._plane(name, 'head-seat', (0, 0, 0), (0, 0, -1), {'dk': 28.8, 'k': 7.2, 'normal_z': -1})],
            'Gantry to base, from below; the maker built with threaded rod instead. 28.8 across the flange and 7.2 high: isle, from the part the maker names.')
    family('csk-screw-short', 'Socket countersunk screw, shorter than the ISO 10642 table', 'at-screw', '', ['thread', 'nominal_length', 'head_form', 'drive', 'thread_extent'], {'M3': csk['M3']}, {'kind': 'as sold', 'series': [6]}, 'fasteners-wb:iso10642def.csv', 'screw', BEYOND % 'M3 from 8')
    c = csk['M3']
    t = round(6 - c['csh_height'], 2)
    name = 'csk-screw-short-M3x6'
    variant(name, 'csk-screw-short', 'M3', 'M3x6 countersunk, head as ISO 10642', {'thread': 'M3', 'nominal_length': 6, 'head_form': 'countersunk', 'drive': 'hex socket', 'thread_extent': 'full'}, dict(c, d=3, L=6), 6,
            [C._feature(name, 'thread', 'thread', 'M3x0.5', 'male', (0, 0, -c['csh_height']), (0, 0, -1), t, {'pitch': c['P'], 'd': 3, 'thread_length': t, 'L': 6}, ('rz',), basis='knob', notes='L is measured over the head; the thread is taken to the head')], BEYOND % 'M3 from 8')

    family('iso2338', 'ISO 2338 Parallel pin, unhardened', 'at-pin', 'ISO 2338', ['diameter', 'nominal_length'], {k: PINS[k] for k in ('3', '6')}, {'kind': 'stepped', 'per_size': {k: PIN_RANGE[k] for k in ('3', '6')}}, 'fasteners-wb:iso2338def.csv', 'washer',
           'The Milo\'s CAD names ISO 2338, its hardware list ISO 2340 (pins with a hole): the CAD draws them plain.')
    family('pin-shop-length', 'Parallel pin in a length the ISO 2338 series leaves out', 'at-pin', '', ['diameter', 'nominal_length'], {'5': PINS['5']}, {'kind': 'as sold', 'series': [15]}, 'fasteners-wb:iso2338def.csv', 'washer', 'The series has 14 and 16. The maker takes 14 or 15.')
    for fam, d, length in (('iso2338', 3, 20), ('iso2338', 6, 30), ('pin-shop-length', 5, 15)):
        name = '%s-%dx%d' % (fam, d, length)
        variant(name, fam, str(d), 'Parallel pin %dx%d' % (d, length), {'diameter': d, 'nominal_length': length}, dict(PINS[str(d)], L=length), length,
                [C._feature(name, 'shank', 'cylinder', 'd%d' % d, 'male', (0, 0, 0), (0, 0, 1), length, {'d': d, 'L': length, 'chamfer': PINS[str(d)]['c']}, ('tz', 'rz'), notes='tolerance class not stated by the maker')])

    family('shoulder-screw-short', 'Shoulder screw, shorter than the ISO 7379 table', 'at-screw', '', ['thread', 'shoulder_d', 'shoulder_length'], {'M5': SHOULDER}, {'kind': 'as sold', 'series': [4]}, 'fasteners-wb:iso7379def.csv', 'screw',
           'Head and hexagon as the table\'s row M5; shoulder 4 and thread 6 as the maker\'s CAD and hardware list, where the table begins at 10 and has 9.5.')
    name = 'shoulder-screw-short-M5-6x4'
    variant(name, 'shoulder-screw-short', 'M5', 'Shoulder 6x4, thread M5x6', {'thread': 'M5', 'shoulder_d': 6, 'shoulder_length': 4}, SHOULDER, 4,
            [C._feature(name, 'shoulder', 'cylinder', 'd6', 'male', (0, 0, 0), (0, 0, -1), 4, {'d': 6, 'L': 4}, ('rz',), notes='tolerance class not stated by the maker'),
             C._feature(name, 'thread', 'thread', 'M5x0.8', 'male', (0, 0, -4), (0, 0, -1), 6, {'pitch': 0.8, 'd': 5, 'thread_length': 6, 'L': 10}, ('rz',), notes='helical: tz is coupled to rz by the pitch'),
             C._plane(name, 'head-seat', (0, 0, 0), (0, 0, -1), {'dk': 10, 'k': 4.5, 'normal_z': -1})])

    # ---- no table: measured in the maker's CAD
    cad = 'Measured in the CAD of the Milo V2.0; no standard claimed.'
    family('disc-spring', 'Disc spring', 'at-washer', '', ['outer_d', 'inner_d', 'thickness'], {'20x10.2': dict(De=20, Di=10.2, t=0.6)}, {'kind': 'none'}, SRC_MILO, 'washer', cad)
    name = 'disc-spring-20x10.2x0.6'
    variant(name, 'disc-spring', '20x10.2', 'Disc spring 20 x 10.2 x 0.6', {'outer_d': 20, 'inner_d': 10.2, 'thickness': 0.6}, dict(De=20, Di=10.2, t=0.6, l0=-1), 0.6, [C._feature(name, 'bore', 'cylinder', 'd10.2', 'female', (0, 0, 0), (0, 0, 1), 0.6, {'d': 10.2, 'D': 20}, ('tz', 'rz'), basis='measured')],
            'The hardware list names DIN 2093 and 0.6 thick, "thinner or thicker can also be used"; the CAD draws one of 1.0 thick, 1.53 high. Free height of the 0.6 one and its force: unknown.')
    family('grease-nipple', 'Grease nipple', 'at-nipple', '', ['thread'], {'M5': dict(d=5, L=15.0, across=8.1)}, {'kind': 'none'}, SRC_MILO, 'screw', cad + ' The hardware list names DIN 71412, of which no open table was found.')
    name = 'grease-nipple-M5'
    variant(name, 'grease-nipple', 'M5', 'Grease nipple M5, straight', {'thread': 'M5'}, dict(d=5, L=15.0, across=8.1, hexagon=7.0), 15.0, [C._feature(name, 'thread', 'thread', 'M5', 'male', (0, 0, 0), (0, 0, -1), 4.9, {'pitch': -1, 'd': 5, 'thread_length': 4.9}, ('rz',), basis='measured', notes='pitch not stated')])
    INS = {'M3': dict(d=3, D=4.6, L=3.0, lead=4.0), 'M5': dict(d=5, D=7.1, L=5.8, lead=6.4)}
    family('heat-insert-cnckitchen', 'Heat-set insert, CNC Kitchen', 'at-insert', '', ['thread', 'length'], INS, {'kind': 'by size'}, SRC_MILO, 'nut', cad + ' D: over the knurl; lead: first step that centres it in the hole. The printed hole is the part designer\'s.')
    for size, q in INS.items():
        name = 'heat-insert-cnckitchen-%sx%g' % (size, q['L'])
        variant(name, 'heat-insert-cnckitchen', size, 'CNC Kitchen %s x %g' % (size, q['L']), {'thread': size, 'length': q['L']}, q, q['L'],
                [C._feature(name, 'thread', 'thread', '%sx%g' % (size, cap[size]['P']), 'female', (0, 0, 0), (0, 0, 1), q['L'], {'pitch': cap[size]['P'], 'd': q['d'], 'L': q['L']}, ('rz',), basis='measured', notes='coarse pitch taken'),
                 C._feature(name, 'knurl', 'cylinder', 'd%g' % q['D'], 'male', (0, 0, 0), (0, 0, 1), q['L'], {'d': q['D'], 'L': q['L']}, (), basis='measured')])
    family('self-tapping-plastic', 'Self-tapping screw for plastics', 'at-screw', '', ['thread', 'nominal_length'], {'M2': dict(d=2.2, dk=3.75, P=-1)}, {'kind': 'as sold', 'series': [10]}, SRC_MILO, 'screw', cad)
    name = 'self-tapping-plastic-M2x10'
    variant(name, 'self-tapping-plastic', 'M2', 'Self-tapping 2x10', {'thread': 'M2', 'nominal_length': 10}, dict(d=2.2, dk=3.75, P=-1, L=10), 10, [C._feature(name, 'thread', 'thread', 'self-tapping-2.2', 'male', (0, 0, 0), (0, 0, -1), -1, {'pitch': -1, 'd': 2.2, 'L': 10}, ('rz',), basis='measured', notes='cuts its own thread; pitch not stated')],
            'Measured 2.2 over the thread, head 3.75; 9.6 over all in the CAD, 10 by name.')
    # ---- the Voron 2.4 (mkw-2): measured in its CAD; no standard claimed
    cadv = 'Measured in the CAD of the Voron 2.4; no standard claimed.'
    thr = lambda name, size, L, at=0: C._feature(name, 'thread', 'thread', '%sx%g' % (size, cap[size]['P']), 'female', (0, 0, at), (0, 0, 1), L, {'pitch': cap[size]['P'], 'd': int(size[1:]), 'L': L}, ('rz',), basis='measured', notes='coarse pitch taken')  # noqa: E731
    family('heat-insert-voron', 'Heat-set insert, as the Voron uses it', 'at-insert', '', ['thread', 'length'], {'M3': dict(d=3, D=5.0, L=4.0, lead=4.24)}, {'kind': 'by size'}, SRC_VORON, 'nut', cadv + ' D: over the knurl; lead: first step that centres it in the hole.')
    name = 'heat-insert-voron-M3x4'
    variant(name, 'heat-insert-voron', 'M3', 'M3 insert, 5 across, 4 long', {'thread': 'M3', 'length': 4}, dict(d=3, D=5.0, L=4.0, lead=4.24), 4.0,
            [thr(name, 'M3', 4.0), C._feature(name, 'knurl', 'cylinder', 'd5', 'male', (0, 0, 0), (0, 0, 1), 4.0, {'d': 5.0, 'L': 4.0}, (), basis='measured')])
    DROP = {'M3': dict(d=3, L=12.5, W=7.7, H=4.3), 'M5': dict(d=5, L=13.0, W=7.7, H=4.3)}
    family('tnut-dropin-slot6', 'Drop-in T-nut for 20 mm beams, slot 6', 'at-tnut', '', ['thread'], DROP, {'kind': 'none'}, SRC_VORON, 'nut', cadv + ' Goes in from the front and is held by a ball or spring, force unknown.')
    for size, q in DROP.items():
        name = 'tnut-dropin-slot6-%s' % size
        variant(name, 'tnut-dropin-slot6', size, 'Drop-in T-nut %s, %g x %g x %g' % (size, q['L'], q['W'], q['H']), {'thread': size}, q, q['H'], [thr(name, size, q['H'])])
    family('shim', 'Shim', 'at-washer', '', ['inner_d', 'outer_d', 'thickness'], {'5x10': dict(d1=5.3, d2=10, h=1.0)}, {'kind': 'none'}, SRC_VORON, 'washer', cadv)
    name = 'shim-5x10x1'
    variant(name, 'shim', '5x10', 'Shim 5 x 10 x 1', {'inner_d': 5, 'outer_d': 10, 'thickness': 1}, dict(d1=5.3, d2=10, h=1.0), 1.0, [C._feature(name, 'bore', 'cylinder', 'd5.3', 'female', (0, 0, 0), (0, 0, 1), 1.0, {'d': 5.3, 'D': 10}, ('tz', 'rz'), basis='measured', notes='bore worked out from the volume of the solid')])
    SQ = {'12': dict(a=12.0, h=1.5), '9.75': dict(a=9.75, h=1.5)}
    family('square-washer', 'Square washer', 'at-washer', '', ['side', 'thickness'], SQ, {'kind': 'none'}, SRC_VORON, 'washer', cadv + ' Its bore was not read.')
    for size, q in SQ.items():
        name = 'square-washer-%sx1.5' % size
        variant(name, 'square-washer', size, 'Square washer %s x 1.5' % size, {'side': q['a'], 'thickness': q['h']}, q, q['h'], [C._feature(name, 'bore', 'cylinder', 'bore', 'female', (0, 0, 0), (0, 0, 1), 1.5, {'d': -1}, ('tz', 'rz'), basis='measured', notes='bore not read')])
    family('knurled-nut', 'Knurled nut', 'at-nut', '', ['thread', 'height'], {'M4': dict(d=4, dk=12.0, ds=8.0, h=8.0)}, {'kind': 'none'}, SRC_VORON, 'nut', cadv + ' The CAD names it DIN 466-B, whose table was not read. Used as a spacer of 8 under the bed, an M3 screw going through.')
    name = 'knurled-nut-M4-12x8'
    variant(name, 'knurled-nut', 'M4', 'Knurled nut M4, 12 across, 8 high', {'thread': 'M4', 'height': 8}, dict(d=4, dk=12.0, ds=8.0, h=8.0), 8.0, [thr(name, 'M4', 8.0)])
    family('grub-screw-short', 'Set screw, shorter than the ISO 4026 table', 'at-screw', '', ['thread', 'nominal_length'], {'M3': dict(d=3, P=0.5)}, {'kind': 'as sold', 'series': [2]}, SRC_VORON, 'screw', cadv + ' Our table begins at 3.')
    name = 'grub-screw-short-M3x2'
    variant(name, 'grub-screw-short', 'M3', 'Set screw M3x2', {'thread': 'M3', 'nominal_length': 2}, dict(d=3, P=0.5, L=2), 2, [C._feature(name, 'thread', 'thread', 'M3x0.5', 'male', (0, 0, 0), (0, 0, -1), 2, {'pitch': 0.5, 'd': 3, 'thread_length': 2, 'L': 2}, ('rz',), basis='measured')])
    sources = [_source('fasteners-wb:iso2338def.csv', 'fasteners-wb-fddd07a / FsData/iso2338def.csv', WB + 'iso2338def.csv', 'fddd07af422b7d3a69098b32333711c5eeae184c', 'custom/upstream/fasteners-wb-fddd07a/FsData/iso2338def.csv', '2312436ebe617ce63f4d12d5c6efced648b5715fa8ecef0b1d4a211c74438e2f', 1342, 3, 'read as data; only the sizes named here are taken', 'GPL-2.0-only',
                       'custom/upstream/fasteners-wb-fddd07a/LICENSE', 'LICENSE: GNU General Public License Version 2; numbers only, as the catalogue\'s other tables'),
               _source('fasteners-wb:iso7379def.csv', 'fasteners-wb-fddd07a / FsData/iso7379def.csv', WB + 'iso7379def.csv', 'fddd07af422b7d3a69098b32333711c5eeae184c', 'custom/upstream/fasteners-wb-fddd07a/FsData/iso7379def.csv', '2f1ecf1b96e64dae8258c2310c12ddc89d483a29c51ff58df64f7c971e77796c', 796, 1, 'read as data; only the sizes named here are taken', 'GPL-2.0-only',
                       'custom/upstream/fasteners-wb-fddd07a/LICENSE', 'LICENSE: GNU General Public License Version 2; numbers only, as the catalogue\'s other tables'),
               _source(SRC_MILO, 'Milo V2.0 CAD', MILO + 'CAD/Milo-V2-RC3.step.zip', '80bf5f4439b0e11f6d4bca8fe13f7c01899cd92b', '', '49c5e2578ef90bdb72c6af6920c38ecb4274bc4d46526f9355a6a1fe10ad5802', 66390041, 5, 'not kept in this repository; measured with FreeCAD 1.1.4', 'GPL-3.0', MILO + 'LICENSE', 'LICENSE file read: GNU General Public License Version 3'),
               _source(SRC_VORON, 'Voron 2.4 CAD', VORON + 'CAD/Voron_2.4r2_Assembly_STEP.zip', 'fa5d851069ae1991f802d93587ac8d4c8b52a8b6', '', '36c6c58e096aa89aa05a0ef22f3b49cbceedc950424332772461ab0c779cc1c6', 41533391, 9, 'not kept in this repository; measured with FreeCAD 1.1.4', 'GPL-3.0', VORON + 'LICENSE', 'LICENSE file read: GNU General Public License Version 3'),
               _source(SRC_BILL, 'Bill the Bootstrap Mill, SolidWorks files', BILL, '8701e089', '', '', 0, 1, 'not kept in this repository; read by isle with our own converter, no single file to take a checksum of', 'CERN-OHL-S-2.0', BILL, 'README: CERN-OHL-S-2.0; as read by isle')]
    for f in F:                                                                                     # the catalogue's defaults say steel screw, nut or washer; these differ
        if f['name'] in ('heat-insert-cnckitchen', 'heat-insert-voron'):
            f.update(material_default_ids_json='[]', material_alternative_ids_json=json.dumps(['brass_lead_free']), material_legacy_ids_json=json.dumps(['brass_leaded']), notes=f['notes'] + ' Brass; whether with lead is not stated.')
        elif f['name'] in ('disc-spring', 'grease-nipple', 'self-tapping-plastic', 'iso2338', 'pin-shop-length', 'tnut-dropin-slot6', 'shim', 'square-washer', 'knurled-nut', 'grub-screw-short'):
            f.update(material_default_ids_json=json.dumps(['steel_carbon']), material_alternative_ids_json='[]', material_legacy_ids_json='[]', notes=(f['notes'] + ' Steel taken; the maker does not state it.').strip())
    return sources, _own(F), _own(V), _own(X)


#: how the Milo's CAD names them -> our rows; what has no row yet is named in OWED
OWED = ['TR8x8 hexagonal lock nut: not drawn, no open measures', 'roll-in T-nuts M3 and M5 for V-slot: not drawn, no open measures']
