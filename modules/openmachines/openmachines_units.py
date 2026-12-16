"""
@module openmachines.openmachines_units

spec-metric (arc mpm): metric values beside every OpenDesignSpec's printed value. The printed value and unit stay the
citation; the metric value is derived from them here, at seed time, never typed.

- Every factor derives from exact definitions (NIST SP 811 (2008) Appendix B): 1 in = 0.0254 m, 1 lb = 0.45359237 kg,
  g_n = 9.80665 m/s^2, 1 US gal = 231 in^3, 1 mile = 5280 ft, 1 hp = 550 ft·lbf/s, 1 BTU (IT) = 1055.05585262 J,
  1 torr = 101325/760 Pa, conventional mmHg = 13595.1 kg/m^3 x g_n x 1 mm, 1 short ton = 2000 lb.
- One metric unit per dimension: length mm (feet and miles: m and km), area m^2 (in^2: mm^2), volume L (cubic
  inches: cm^3; cubic feet / yards, board feet, cords: m^3), mass kg (tons: t), force N, torque N·m, pressure bar,
  power kW, energy kJ, temperature °C, flow L/min, speed km/h, m/min or mm/s, fuel economy km/L.
- metric_basis says what was done: 'converted: ...', 'metric as printed', 'no unit system' (currency, counts,
  time, electrical, ratios, angles), 'no unit printed', or 'not converted: <reason>' (metric fields left empty).
- Readings that rest on OSE's own usage are named in the basis: OSE's tons are US short tons (it writes "120 ton
  (108 metric tons)"), its gallons US gallons (it computes with 231 in^3/gal), its hp mechanical hp.
"""
import re

IN = 0.0254                        # m
LB = 0.45359237                    # kg
G_N = 9.80665                      # m/s^2
LBF = LB * G_N                     # N
FT = 12 * IN
MILE = 5280 * FT
GAL = 231 * IN ** 3                # m^3
PSI = LBF / IN ** 2                # Pa
HP = 550 * FT * LBF                # W
BTU = 1055.05585262                # J (IT)
TORR = 101325 / 760                # Pa
INHG = 13595.1 * G_N * IN          # Pa (conventional)
SHORT_TON = 2000 * LB              # kg
KGF = G_N                          # N
SOURCE = ('NIST SP 811 (2008) Appendix B: exact definitions of the inch, pound, g_n, US gallon, mile, hp, BTU (IT), '
          'torr, conventional mmHg, short ton')

# token -> (metric unit, factor, note). Keys are lower-case unless the case carries meaning (single letters).
_IMP = {
    # length
    'in': ('mm', IN * 1e3, ''), 'inch': ('mm', IN * 1e3, ''), 'inches': ('mm', IN * 1e3, ''),
    '"': ('mm', IN * 1e3, ''), 'mil': ('mm', IN, ''), 'thousandths of an inch': ('mm', IN, ''),
    'ft': ('m', FT, ''), 'foot': ('m', FT, ''), 'feet': ('m', FT, ''), "'": ('m', FT, ''),
    'linear feet': ('m', FT, ''), 'miles': ('km', MILE / 1e3, ''), 'mile': ('km', MILE / 1e3, ''),
    'mi': ('km', MILE / 1e3, ''),
    # area
    'sf': ('m^2', FT ** 2, ''), 'sq ft': ('m^2', FT ** 2, ''), 'sq.ft.': ('m^2', FT ** 2, ''),
    'square foot': ('m^2', FT ** 2, ''), 'square feet': ('m^2', FT ** 2, ''),
    # volume
    'cu in': ('cm^3', IN ** 3 * 1e6, ''), 'cubic inch': ('cm^3', IN ** 3 * 1e6, ''),
    'cipr': ('cm^3/rev', IN ** 3 * 1e6, ''),
    'cu yd': ('m^3', (3 * FT) ** 3, ''), 'cubic foot': ('m^3', FT ** 3, ''),
    'bf': ('m^3', 144 * IN ** 3, 'board foot = 144 in^3'), 'board feet': ('m^3', 144 * IN ** 3, 'board foot = 144 in^3'),
    'cords': ('m^3', 128 * FT ** 3, 'cord = 128 ft^3'),
    'gal': ('L', GAL * 1e3, 'US gallon'), 'gallon': ('L', GAL * 1e3, 'US gallon'),
    'gallons': ('L', GAL * 1e3, 'US gallon'),
    # flow
    'gpm': ('L/min', GAL * 1e3, 'US gallon'), 'gallon per minute': ('L/min', GAL * 1e3, 'US gallon'),
    'gallons per minute': ('L/min', GAL * 1e3, 'US gallon'), 'gallons/minute': ('L/min', GAL * 1e3, 'US gallon'),
    'gallon per hour': ('L/h', GAL * 1e3, 'US gallon'),
    # mass (lb is resolved by key: mass, force, or refused for torque; see _pound)
    'short tons': ('t', SHORT_TON / 1e3, 'short ton = 2000 lb'),
    'ton': ('t', SHORT_TON / 1e3, 'US short ton, as OSE uses it'), 'tons': ('t', SHORT_TON / 1e3, 'US short ton, as OSE uses it'),
    'lb': ('kg', LB, 'lb as mass'), 'lbs': ('kg', LB, 'lb as mass'), 'pounds': ('kg', LB, 'lb as mass'),
    # force
    'lbf': ('N', LBF, ''),
    # torque
    'ft-lb': ('N·m', FT * LBF, ''), 'ft-lbs': ('N·m', FT * LBF, ''), 'lb ft': ('N·m', FT * LBF, ''),
    'in lb': ('N·m', IN * LBF, ''), 'in-lb': ('N·m', IN * LBF, ''), 'in-lbs': ('N·m', IN * LBF, ''),
    'inch lb': ('N·m', IN * LBF, ''), 'inch pound': ('N·m', IN * LBF, ''), 'inch pounds': ('N·m', IN * LBF, ''),
    'oz.in': ('N·m', IN * LBF / 16, 'ounce-force inch'), 'in oz': ('N·m', IN * LBF / 16, 'ounce-force inch'),
    'kg cm': ('N·m', KGF / 100, 'kilogram-force cm'), 'kg-cm': ('N·m', KGF / 100, 'kilogram-force cm'),
    'kg-m': ('N·m', KGF, 'kilogram-force m'),
    # pressure
    'psi': ('bar', PSI / 1e5, ''), 'psig': ('bar', PSI / 1e5, 'gauge pressure'),
    'inches of mercury': ('bar', INHG / 1e5, 'conventional inHg'), 'torres': ('bar', TORR / 1e5, 'torr'),
    # power, energy
    'hp': ('kW', HP / 1e3, 'mechanical hp'), 'horsepower': ('kW', HP / 1e3, 'mechanical hp'),
    'btu': ('kJ', BTU / 1e3, 'BTU (IT)'), 'kbtu': ('kJ', BTU, 'BTU (IT)'),
    # speed
    'mph': ('km/h', MILE / 1e3, ''), 'mi/hr': ('km/h', MILE / 1e3, ''),
    'ipm': ('mm/min', IN * 1e3, 'inches per minute'), 'in/sec': ('mm/s', IN * 1e3, ''),
    'inch/second': ('mm/s', IN * 1e3, ''), 'feet per minute': ('m/min', FT, ''), 'ft per minute': ('m/min', FT, ''),
    # fuel economy
    'mpg': ('km/L', MILE / 1e3 / (GAL * 1e3), 'US gallon'),
}
#: whole printed units that need more than token arithmetic
_WHOLE = {
    'kbtu/hr': ('kW', BTU / 3600, 'BTU (IT) per hour'),
    'cubic yards of soil per hour': ('m^3 of soil/h', (3 * FT) ** 3, ''),
    'R': ('m^2·K/W (RSI)', FT ** 2 * (5 / 9) * 3600 / BTU, 'US R-value (ft^2·°F·h/BTU)'),
}
_TEMP_F = {'F', '°F', 'degrees F'}
_TEMP_C = {'C', '°C', 'degree Celsius', 'Celsius'}
_TON = {'ton', 'tons', 'T'}
_POUND = {'lb', 'lbs', 'pounds'}
_METRIC = {
    'mm': 'mm', 'cm': 'cm', 'm': 'm', 'meter': 'm', 'micron': 'µm', 'nm': 'nm', 'km': 'km',
    'm2': 'm^2', 'sq meters': 'm^2', 'square meters': 'm^2', 'm3': 'm^3', 'l': 'L', 'ml': 'mL', 'cc': 'cm^3',
    'kg': 'kg', 'g': 'g', 'grams': 'g', 'kw': 'kW', 'w': 'W', 'watt': 'W', 'watts': 'W',
    'kwh': 'kWh', 'kwhr': 'kWh', 'kw-hours': 'kWh', 'bar': 'bar', 'k': 'K', 's': 's', 'min': 'min',
    'kg char': 'kg char', 'kg day': 'kg/day', 'cubic meter': 'm^3', 'square meter': 'm^2', 'm²': 'm^2',
}
_NOT_CONVERTED = {
    '°': 'temperature printed without its scale',
    'PS': 'printed "PS" for a steam pressure (a psi typo or Pferdestärke): not assumed',
    'lbs?': 'the page itself marks the unit as uncertain ("80.8 ?")',
    'gmp': 'printed "gmp" (likely gpm): not assumed',
    '$55k': 'malformed unit (currency and multiplier in the unit)',
}
#: a token that names an imperial unit but is in no table above must not pass as unit-free
_IMPERIAL_HINT = re.compile(r'\b(in|inch|inches|ft|foot|feet|yd|yards?|mi|miles?|lbs?|pounds?|oz|ounces?|gal|gallons?|'
                            r'tons?|hp|psi|btu|cu|sq|°f)\b', re.I)
_FORCE_KEY = re.compile(r'force|pull|traction|thrust|pressure|spring_load|punch|winch')
_TORQUE_KEY = re.compile(r'torque')


def _token(tok):
    """One unit token -> (metric unit, factor, note, kind) where kind is 'imperial'|'metric'|'neutral', or None."""
    t = tok.strip()
    low = t.lower()
    if low in _IMP:
        m, f, n = _IMP[low]
        return m, f, n, 'imperial'
    if t == 'Nm' or low == 'n·m':
        return 'N·m', 1.0, '', 'metric'
    if low in _METRIC:
        return _METRIC[low], 1.0, '', 'metric'
    if t == 'v':
        return 'V', 1.0, '', 'neutral'
    if _IMPERIAL_HINT.search(t):
        return None
    return t, 1.0, '', 'neutral'


def convert(value, low, high, unit, key='', kind='value'):
    """-> dict(metric_value, metric_low, metric_high, metric_unit, metric_basis) for one spec as printed."""
    empty = dict(metric_value=0.0, metric_low=0.0, metric_high=0.0, metric_unit='')
    if kind == 'text' or not (value or low or high):
        return dict(empty, metric_basis='no number')
    if unit == '':
        return dict(metric_value=value, metric_low=low, metric_high=high, metric_unit='',
                    metric_basis='no unit printed')
    if unit in _NOT_CONVERTED:
        return dict(empty, metric_basis='not converted: ' + _NOT_CONVERTED[unit])

    def scaled(m, f, basis, off=0.0):
        g = (lambda v: (v - off) * f if v else 0.0)
        return dict(metric_value=g(value), metric_low=g(low), metric_high=g(high), metric_unit=m, metric_basis=basis)

    if unit in _TEMP_F:
        return scaled('°C', 5 / 9, 'converted: °F to °C, (F - 32) x 5/9, read as an absolute temperature', off=32)
    if unit in _TEMP_C:
        return dict(metric_value=value, metric_low=low, metric_high=high, metric_unit='°C',
                    metric_basis='metric as printed')
    w = _WHOLE.get(unit) or _WHOLE.get(unit.lower())
    if w:
        m, f, n = w
        return scaled(m, f, 'converted: %s x %.10g%s' % (unit, f, ' (%s)' % n if n else ''))
    if unit in _TON:
        if _FORCE_KEY.search(key):
            f = SHORT_TON * G_N
            return scaled('N', f, 'converted: short ton-force (2000 lbf) x %.10g; OSE\'s tons are US short tons '
                                  '(it writes "120 ton (108 metric tons)")' % f)
        return scaled('t', SHORT_TON / 1e3, 'converted: short ton x 0.90718474 t; OSE\'s tons are US short tons '
                                            '(it writes "120 ton (108 metric tons)")')
    if unit in _POUND:
        if _TORQUE_KEY.search(key):
            return dict(empty, metric_basis='not converted: a torque printed in pounds (a force or mass unit); the '
                                            'lever arm is not stated')
        if _FORCE_KEY.search(key):
            return scaled('N', LBF, 'converted: lbf x %.10g (the key names a force)' % LBF)
        return scaled('kg', LB, 'converted: lb x 0.45359237 (mass)')

    # token arithmetic: numerator / denominator(s), split on '/' and ' per '
    parts = [p for p in re.split(r'\s*/\s*|\s+per\s+', unit) if p]
    conv, notes, kinds = [], [], set()
    for p in parts:
        t = _token(p)
        if t is None:
            return dict(empty, metric_basis='not converted: unit "%s" is not in the table' % unit)
        conv.append(t)
        kinds.add(t[3])
        if t[2]:
            notes.append(t[2])
    f = conv[0][1]
    for t in conv[1:]:
        f /= t[1]
    m = '/'.join(t[0] for t in conv)
    if kinds == {'neutral'}:
        return dict(metric_value=value, metric_low=low, metric_high=high, metric_unit=m,
                    metric_basis='no unit system')
    if 'imperial' not in kinds:
        return dict(metric_value=value, metric_low=low, metric_high=high, metric_unit=m,
                    metric_basis='metric as printed')
    return scaled(m, f, 'converted: %s x %.10g%s' % (unit, f, ' (%s)' % ', '.join(sorted(set(notes))) if notes
                                                     else ''))


def with_metric(spec_rows):
    """Spec rows with metric_* fields added (a copy; the printed fields are untouched)."""
    return [dict(s, **convert(s['value'], s['low'], s['high'], s['unit'], s['key'], s.get('kind', 'value')))
            for s in spec_rows]
