"""
@module mech.custom.material_enamels

The ENAMEL section of the one material model (Dustin 2026-12-17: "make an enamel section of materials and a section
dedicated specifically to wire enamels rated for different temperatures"). NEW_MATERIALS-shaped rows, contributed the
way material_gears / material_printing contribute theirs; the family rows and lineage are in
materialsScience.material_families_seed (enamel-family > wire-enamel-family > one row per enamel type).

A wire enamel here is a FLEXIBLE COAT ON THE WIRE (insulation route 1). Rigid insulators that are baked into the
spool (geopolymer, epoxy, sodium silicate) are NOT wire enamels: the spool is the insulation there (route 2,
motors.custom.winding_insulation) and they stay ordinary matrix materials.

Every value is cited; what a source does not state is absent. thermalClass = the temperature of a 20 000 h life.
The oleoresinous row carries an OPEN, UNTESTED low-toxicity recipe in its description: its breakdown voltage and
life are unknown and no row claims them.
"""
from mech.custom.material_core import V

READ = 'read 2026-12-17'
SRC_MWS = ('MWS Wire Industries, "Magnet Wire Insulation Guide" (https://mwswire.com/wp-content/uploads/2024/01/'
           'MWS-magnet-wire-insulation-guide.pdf, %s)' % READ)
SRC_WP_CLASS = ('Wikipedia "Magnet wire" (CC BY-SA): the class is "the temperature of the wire at which it has a '
                '20,000 hour service life" (%s)' % READ)
SRC_LOBBEN = ('Lobben P., Machinists\' and Draftsmen\'s Handbook, 1910 (public domain), p. 466 '
              '(https://runeberg.org/lobben/0486.html, %s)' % READ)
SRC_SABIN = ('Sabin A.H., The Industrial and Artistic Technology of Paint and Varnish, Wiley 1917 (public domain), '
             'pp. 136-154 (https://archive.org/details/cu31924015348547, %s)' % READ)
SRC_PATENTS = 'US 835,327 (1906), US 1,896,041 (1933), US 2,216,234 (1940): expired patents (%s)' % READ
TAGS = ['enamel', 'wire-enamel', 'coating', 'electrical-insulation']
OPEN_RECIPE = (
    'OPEN ROUTE (untested here): tung and / or linseed oil cooked with a natural resin and thinned with turpentine, '
    'wiped on in several coats and baked at roughly 300-400 C (US 2,216,234: three coats, about 735 F). '
    'Low-toxicity choices: NO drier first - baking enamels "are commonly made without any driers in them at all" '
    '(Sabin p. 148) and tung oil polymerises on heating; resin = ester gum, else rosin hardened with 5-6 % lime '
    '(Sabin pp. 138, 153); if the cure is too slow, iron resinate at about 0.01 % iron (the iron share of US '
    '2,216,234 Example IV), never lead, cobalt or vanadium. Pre-cook tung oil with rosin or linseed (about 420 F) '
    'so it does not gel or wrinkle (Sabin pp. 136-137). UNKNOWN: breakdown voltage, pinholes, life at 100 C, and '
    'whether a drier-free film cures in a short wire-oven pass.')


def _enamel(name, display, cls_c, chemistry, availability, extra='', aliases=()):
    c = lambda *a, **k: V(*a, basis='cited', **k)  # noqa: E731
    return dict(
        name=name, display_name=display, kind='pure', category='', aliases=list(aliases),
        tags=TAGS + ['thermal-class-%d' % cls_c, availability],
        description='%s wire enamel, thermal class %d C. %s%s' % (
            chemistry, cls_c, 'Commercial only: a synthetic polymer with no local route. '
            if availability == 'commercial' else '', extra),
        sections=[('thermal', '', '', [c('thermalClass', float(cls_c), source=SRC_MWS + '; ' + SRC_WP_CLASS,
                                         note='20 000 h life at this wire temperature')])])


def enamel_new_materials():
    """NEW_MATERIALS-shaped entries: the wire enamels by temperature class"""
    ol = _enamel('wire-enamel-oleoresinous', 'Oleoresinous "plain enamel" (baked oil + natural resin)', 105,
                 'Oleoresinous (drying oil + natural resin)', 'open-make',
                 'The earliest film insulation and the only one makeable from plant materials. ' + OPEN_RECIPE,
                 aliases=['plain-enamel', 'oil-resin-enamel'])
    ol['sections'][0][3].append(V('maxServiceTemperature', 100.0, basis='cited', source=SRC_LOBBEN,
                                  note='enamelled wire stands 100 C (212 F) "without injury"; adds 1-2 mils to '
                                       'the diameter'))
    return [
        ol,
        _enamel('wire-enamel-polyvinyl-formal', 'Polyvinyl formal ("Formvar")', 105, 'Modified polyvinyl resin',
                'commercial', 'Excellent abrasion resistance.', aliases=['formvar']),
        _enamel('wire-enamel-polyurethane-155', 'Polyurethane, class 155', 155, 'Modified polyurethane',
                'commercial', 'Solderable (about 390 C).'),
        _enamel('wire-enamel-polyurethane-180', 'Polyurethane, class 180', 180, 'Modified polyurethane',
                'commercial', 'Solderable.'),
        _enamel('wire-enamel-polyester-imide-180', 'Polyester-imide, class 180', 180, 'Modified polyester (class H)',
                'commercial', 'Not solderable: stripped mechanically or chemically.'),
        _enamel('wire-enamel-polyester-amide-imide-200', 'Polyester with amide-imide topcoat, class 200', 200,
                'THEIC polyester + polyamide-imide overcoat', 'commercial', 'Inverter-duty motors.'),
        _enamel('wire-enamel-polyimide-240', 'Polyimide (ML), class 240', 240, 'Aromatic polyimide', 'commercial',
                'High cut-through resistance.'),
    ]
