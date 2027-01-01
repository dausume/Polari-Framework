"""
@module waste_conversion.custom.reactions

Balanced equations as text, checked atom by atom, and the masses that follow from them.
"""
import re

#: standard atomic weights, abridged (IUPAC)
WEIGHT = dict(H=1.008, C=12.011, N=14.007, O=15.999, Na=22.990, Mg=24.305, Al=26.982, Si=28.085, S=32.06, Cl=35.45,
              K=39.098, Ca=40.078, Ti=47.867, Cr=51.996, Fe=55.845, Sr=87.62)


def atoms(formula):
    """'Ca(OH)2' -> {'Ca': 1, 'O': 2, 'H': 2}"""
    stack, rest = [{}], re.findall(r'([A-Z][a-z]?|\(|\))(\d*)', formula)
    if ''.join(a + b for a, b in rest) != formula or not formula:
        raise ValueError("cannot read the formula '%s'" % formula)
    for part, number in rest:
        n = int(number or 1)
        if part == '(':
            stack.append({})
        elif part == ')':
            for k, v in stack.pop().items():
                stack[-1][k] = stack[-1].get(k, 0) + v * n
        else:
            if part not in WEIGHT:
                raise ValueError("no atomic weight for '%s'" % part)
            stack[-1][part] = stack[-1].get(part, 0) + n
    return stack[0]


def molar(formula):
    return sum(WEIGHT[k] * n for k, n in atoms(formula).items())


def parse(reaction):
    """('2 CO -> C + CO2') -> ({'CO': 2}, {'C': 1, 'CO2': 1})"""
    def side(text):
        out = {}
        for t in text.split(' + '):
            m = re.fullmatch(r'\s*(?:(\d+)\s+)?(\S+)\s*', t)
            if not m:
                raise ValueError("cannot read '%s' in '%s'" % (t, reaction))
            out[m[2]] = out.get(m[2], 0) + int(m[1] or 1)
        return out
    left, right = reaction.split('->')
    return side(left), side(right)


def unbalanced(reaction):
    """atoms that do not add up, {} when all do"""
    total = {}
    for sign, side in zip((1, -1), parse(reaction)):
        for f, n in side.items():
            for k, v in atoms(f).items():
                total[k] = total.get(k, 0) + sign * n * v
    return {k: v for k, v in total.items() if v}


def kg_per_kg(reaction, of, per):
    """kg of one substance that go with 1 kg of another in the reaction, whichever side they stand on"""
    both = {}
    for side in parse(reaction):
        both.update(side)
    return both[of] * molar(of) / (both[per] * molar(per))
