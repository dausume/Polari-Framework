"""
@module shelving.shelving_emulation_seed

The printed shelves that stand in for real building systems, each with the real partner it owes (Dustin 2026-12-30: T-slots, V-slots, bent
steel with punched holes and the other supports there are generators for; the sheet version is "the plywood emulated shelf"; plywood is
worked by laser cutting, industrial origami and CNC as needed). T-slot, V-slot and slotted angle have a real design (2026-12-30); nothing real is simulated or built yet.

@consumers shelving.shelving_seed (seed pairs), shelving.shelving_emulation_selftest
"""
import json

SHELVING_EMULATION_CLASSES = ('ShelvingEmulation',)
_CUT = {'step': 'cut to length', 'tool_ref': '', 'rule_ref': '', 'gap': 'no saw for metal sections is held as a tool'}
_FOLD = [{'step': 'cut and punch the flat sheet', 'tool_ref': '', 'rule_ref': '', 'gap': 'no tool held that cuts or punches steel sheet is chosen'},
         {'step': 'fold it', 'tool_ref': '', 'rule_ref': 'material_origami OrigamiFoldCapability', 'gap': 'fold rules for this steel and thickness not looked up'}]


def _row(order, name, label, emulates, printed_as, differs, material, stock, steps, state='planned', design='', notes='', real=''):
    return dict(name=name, display_name=label, emulates=emulates, order=order, printed_state=state, printed_design_ref=design, printed_as=printed_as,
                printed_differs_json=json.dumps(differs), real_material_ref=material, real_stock=stock, real_steps_json=json.dumps(steps),
                real_design_ref=real, real_simulation_ref='', real_build_ref='', is_prior=True, provenance_id='shelving-emulation', notes=notes)


SEED_SHELVING_EMULATIONS = [
    _row(1, 'emulated-plywood', 'Plywood emulated shelf', 'flat panels with grooves cut in them (plywood)', 'panels 14, 12 and 5 mm thick, printed solid',
         ['14 mm is not a plywood thickness', 'top and soles in two pieces, to fit the printers', 'nut slots inside the panels\' edges, which cannot be cut in plywood that way',
          'drawers printed in one piece'], 'birch-plywood', 'birch plywood sheet',
         [{'step': 'cut thin panels and drawer blanks (laser)', 'tool_ref': 'fabulaser-mini-laser', 'rule_ref': '', 'gap': 'the thickness it cuts through in plywood is not held'},
          {'step': 'fold drawers from thin sheet (industrial origami)', 'tool_ref': '', 'rule_ref': 'line-kerf-dense-linear',
           'gap': 'measured for 3 and 4 mm birch only, inside radius 50 mm or more: too round for a drawer this small as it stands'},
          {'step': 'grooves and thick panels (CNC, as needed)', 'tool_ref': 'milo-v2.0-cnc', 'rule_ref': '', 'gap': 'no plywood feeds, bits or tolerances held'}],
         state='drawn', design='shelving.custom.printed_unit:FIRST', notes='Named by Dustin 2026-12-30.'),
    _row(2, 'emulated-t-slot', 'T-slot emulated shelf', 'aluminium T-slot extrusion frame', '20 mm bars of the same outline, two slots instead of four, flat-printable lips', ['PLA, not aluminium', 'two slots, not four'],
         'aluminium-6063', '20 mm T-slot extrusion', [_CUT], state='drawn', design='shelving.custom.bar_unit:FIRST', real='shelving.custom.bar_unit:FIRST'),
    _row(3, 'emulated-v-slot', 'V-slot emulated shelf', 'aluminium V-slot extrusion frame', 'as T-slot, the opening with 45 degree lead-in', ['PLA, not aluminium', 'two slots, not four'],
         'aluminium-6063', '20 mm V-slot extrusion', [_CUT], state='drawn', design='shelving.custom.bar_unit:FIRST', real='shelving.custom.bar_unit:FIRST'),
    _row(4, 'emulated-slotted-angle', 'Slotted angle emulated shelf', 'bent steel angle with punched holes', '25 mm legs, walls 4 mm (real 1.5)',
         ['walls more than twice the real thickness', 'the ties printed in two pieces'], 'steel-s235', 'steel sheet 1.5 mm, or bought slotted angle', _FOLD, state='drawn', design='shelving.custom.angle_unit:FIRST',
         real='shelving.custom.angle_unit:FIRST'),
    _row(5, 'emulated-strut', 'Strut channel emulated shelf', 'roll-formed strut channel with punched web', '41 mm, walls 4 to 5 mm (real 2.7): a starting figure',
         ['walls about half as thick again to twice the real thickness'], 'steel-s235', 'bought strut channel', [_CUT]),
    _row(7, 'emulated-folded-plywood', 'Folded thin plywood emulated shelf', 'thin plywood folded into hollow panels that act like thicker boards',
         'hollow panels with skins and webs; wall thickness not chosen', ['the folds are printed solid, so the print says nothing about a real folded corner'], 'birch-plywood',
         'birch plywood sheet, 3 or 4 mm', [
             {'step': 'cut the blank and its fold lines (laser)', 'tool_ref': 'fabulaser-mini-laser', 'rule_ref': '', 'gap': 'the thickness it cuts through in plywood is not held'},
             {'step': 'fold tight corners that carry load, and glue them', 'tool_ref': '', 'rule_ref': '',
              'gap': 'no such fold is held for plywood: the kerfed bends held are for non-structural bends only and no tighter than 50 mm'}],
         notes='Dustin 2026-12-30: "origami for folding to use thinner plywood become and act like thicker plywood parts". Section figures: '
               'material_origami.custom.folded_panel.'),
    _row(6, 'emulated-square-tube', 'Square tube emulated shelf', 'welded square steel tube frame', '40 mm, walls about 5 mm (real 2): a starting figure',
         ['walls two and a half times the real thickness', 'screwed, not welded'], 'steel-s235', 'bought 40 x 40 x 2 tube', [_CUT]),
]


def shelving_emulation_seed_pairs():
    from shelving.objects.shelving.ShelvingDrawerContents import ShelvingDrawerContents
    from shelving.objects.shelving.ShelvingEmulation import ShelvingEmulation
    return [('ShelvingEmulation', ShelvingEmulation, SEED_SHELVING_EMULATIONS),
            ('ShelvingDrawerContents', ShelvingDrawerContents, [])]
