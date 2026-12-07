"""@module mech.custom.families.flat_slot_probe

Recorded by custom/freecad/flat_slot_probe.py (FreeCAD headless). Do not edit by hand; rerun the probe.
"""
import json

RECORD = json.loads(r'''
{
 "date": "2026-11-28",
 "eps_mm": 0.02,
 "freecad": "1 1 4 20260928 (Git shallow)",
 "length_mm": 40.0,
 "probe": "flat_slot_probe",
 "systems": {
  "p20-s6-flat": {
   "base": "p20-s6",
   "beam_solids": 1,
   "beam_valid": true,
   "beam_volume_mm3": 8689.481,
   "bearing_area_closed_mm2": 41.283,
   "bracket_leg": {
    "hole": 3.4,
    "t": 3.0,
    "width": 18.0
   },
   "contact_area_mm2": 41.163,
   "contact_common_mm3": 0.0,
   "contact_rise_mm": 0.292843,
   "engagement_mm": 1.8,
   "floor_depth_mm": 6.0,
   "leg_common_beam_mm3": 0.0,
   "leg_common_nut_mm3": 0.0,
   "nut_closed_form_mm3": 192.4668,
   "nut_design_words": {
    "depth": "pocket n 3.1 .. 5 (bottom = screw tip 5 = L 8 - t 3)",
    "hole": "ISO 273 medium M3 = 3.4",
    "insertion": "slide in from a beam end: the body (9.434 wide, 8.5 long) is wider than the 6 opening both ways",
    "length": "2 x 5.7 / sqrt 3 + 2 x 0.8 = 8.1818 -> 8.5",
    "new_design": true,
    "pocket": "s 5.5 + 0.2 = 5.7, m 1.8 + 0.1 = 1.9",
    "source": "Polari design (flat-printable slot T-nut, 2026-11-28); not a source claim",
    "stem": "lip 2 - 0.5 = 1.5",
    "tips": "screw tips L - t = 3, 5, 7, 9, 11, 13, 17, 22, 27 mm (t = 3); allowed [4.8328, 5.0672]",
    "walls": "half-width >= 5.7 / 2 + 0.8 = 3.65 -> n in [2.9328, 5.0672] (2.1343 mm >= m 1.9 needed)"
   },
   "nut_parameters": {
    "clearance_mm": 0.2,
    "hole_diameter_mm": 3.4,
    "length_mm": 8.5,
    "nut_af_mm": 5.7,
    "nut_height_mm": 1.9,
    "nut_top_mm": 3.1,
    "screw_d_mm": 3.0,
    "shoulder_deg": 45.0,
    "slot_depth_mm": 6.0,
    "slot_lip_mm": 2.0,
    "slot_opening_mm": 6.0,
    "slot_undercut_mm": 12.0,
    "stem_height_mm": 1.5,
    "wall_mm": 0.8
   },
   "nut_print": {
    "bed_faces": [
     3
    ],
    "build_direction": "nut -z (stem on the bed)",
    "faces": [
     {
      "area_mm2": 12.0208,
      "face": 0,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 23.0458,
      "face": 1,
      "surface": "Plane",
      "worst_deg": 45.0
     },
     {
      "area_mm2": 13.4542,
      "face": 2,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 38.5246,
      "face": 3,
      "surface": "Plane",
      "worst_deg": 90.0
     },
     {
      "area_mm2": 6.2527,
      "face": 4,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 6.2527,
      "face": 5,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 6.2527,
      "face": 6,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 6.2527,
      "face": 7,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 19.0617,
      "face": 8,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 6.2527,
      "face": 9,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 6.2527,
      "face": 10,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 27.7688,
      "face": 11,
      "surface": "Cylinder",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 13.4542,
      "face": 12,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 12.0208,
      "face": 13,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 23.0458,
      "face": 14,
      "surface": "Plane",
      "worst_deg": 45.0
     },
     {
      "area_mm2": 35.0545,
      "face": 15,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 31.7098,
      "face": 16,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 31.7098,
      "face": 17,
      "surface": "Plane",
      "worst_deg": 0.0
     }
    ],
    "worst_off_bed_deg": 45.0
   },
   "nut_revision": "1542e1cab1df340ba5ba2926c53ae36344de5d9d98f36c9bda3613058699927b",
   "nut_solids": 1,
   "nut_valid": true,
   "nut_volume_mm3": 192.4668,
   "overlap_eps_mm3": 0.582133,
   "profile": "two-slot (N, S t-slot; E, W covered)",
   "pulled_common_mm3": 0.0,
   "pulled_distance_mm": 0.007071,
   "pulled_rise_mm": 0.282843,
   "screw": "iso7380-1-M3x8",
   "screw_common_beam_mm3": 0.0,
   "screw_common_body_mm3": 0.0,
   "screw_common_leg_mm3": 0.0,
   "screw_common_steel_mm3": 0.0,
   "screw_rule": "first L in [t + pocket bottom, t + depth] = [8, 9]",
   "seated_common_mm3": 0.0,
   "seated_distance_mm": 0.2,
   "section_area_mm2": 217.32,
   "section_volume_mm3": 8692.8,
   "steel_common_beam_mm3": 0.0,
   "steel_common_body_mm3": 0.0,
   "steel_nut": {
    "d": 3.0,
    "m": 1.8,
    "row": "iso4035-M3",
    "s_nom": 5.5
   },
   "stem_top_at_contact_mm": 0.207157,
   "thread": "M3",
   "tip_depth_mm": 5.0,
   "tree_sha": "665b4a27c9071d8fbed0da69"
  },
  "p30-s8-flat": {
   "base": "p30-s8",
   "beam_solids": 1,
   "beam_valid": true,
   "beam_volume_mm3": 18489.469,
   "bearing_area_closed_mm2": 104.644,
   "bracket_leg": {
    "hole": 5.5,
    "t": 5.0,
    "width": 27.0
   },
   "contact_area_mm2": 104.482,
   "contact_common_mm3": 0.0,
   "contact_rise_mm": 0.292843,
   "engagement_mm": 2.7,
   "floor_depth_mm": 9.0,
   "leg_common_beam_mm3": 0.0,
   "leg_common_nut_mm3": 0.0,
   "nut_closed_form_mm3": 543.448,
   "nut_design_words": {
    "depth": "pocket n 4.2 .. 7 (bottom = screw tip 7 = L 12 - t 5)",
    "hole": "ISO 273 medium M5 = 5.5",
    "insertion": "slide in from a beam end: the body (14.434 wide, 11.5 long) is wider than the 8 opening both ways",
    "length": "2 x 8.2 / sqrt 3 + 2 x 0.8 = 11.0685 -> 11.5",
    "new_design": true,
    "pocket": "s 8 + 0.2 = 8.2, m 2.7 + 0.1 = 2.8",
    "source": "Polari design (flat-printable slot T-nut, 2026-11-28); not a source claim",
    "stem": "lip 2 - 0.5 = 1.5",
    "tips": "screw tips L - t = 3, 5, 7, 9, 11, 15, 20, 25, 30, 35, 40, 45 mm (t = 5); allowed [5.9828, 7.8172]",
    "walls": "half-width >= 8.2 / 2 + 0.8 = 4.9 -> n in [3.1828, 7.8172] (4.6343 mm >= m 2.8 needed)"
   },
   "nut_parameters": {
    "clearance_mm": 0.2,
    "hole_diameter_mm": 5.5,
    "length_mm": 11.5,
    "nut_af_mm": 8.2,
    "nut_height_mm": 2.8,
    "nut_top_mm": 4.2,
    "screw_d_mm": 5.0,
    "shoulder_deg": 45.0,
    "slot_depth_mm": 9.0,
    "slot_lip_mm": 2.0,
    "slot_opening_mm": 8.0,
    "slot_undercut_mm": 16.5,
    "stem_height_mm": 1.5,
    "wall_mm": 0.8
   },
   "nut_print": {
    "bed_faces": [
     3
    ],
    "build_direction": "nut -z (stem on the bed)",
    "faces": [
     {
      "area_mm2": 24.3952,
      "face": 0,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 55.5748,
      "face": 1,
      "surface": "Plane",
      "worst_deg": 45.0
     },
     {
      "area_mm2": 18.2027,
      "face": 2,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 63.6516,
      "face": 3,
      "surface": "Plane",
      "worst_deg": 90.0
     },
     {
      "area_mm2": 13.256,
      "face": 4,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 13.256,
      "face": 5,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 13.256,
      "face": 6,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 13.256,
      "face": 7,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 34.4831,
      "face": 8,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 13.256,
      "face": 9,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 13.256,
      "face": 10,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 63.9248,
      "face": 11,
      "surface": "Cylinder",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 18.2027,
      "face": 12,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 24.3952,
      "face": 13,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 55.5748,
      "face": 14,
      "surface": "Plane",
      "worst_deg": 45.0
     },
     {
      "area_mm2": 73.2631,
      "face": 15,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 69.0784,
      "face": 16,
      "surface": "Plane",
      "worst_deg": 0.0
     },
     {
      "area_mm2": 69.0784,
      "face": 17,
      "surface": "Plane",
      "worst_deg": 0.0
     }
    ],
    "worst_off_bed_deg": 45.0
   },
   "nut_revision": "6cbe4fd6f70fccc1e1dbda57fa58ae08353c7b078947b268934eb07304089431",
   "nut_solids": 1,
   "nut_valid": true,
   "nut_volume_mm3": 543.448,
   "overlap_eps_mm3": 1.477592,
   "profile": "two-slot (N, S t-slot; E, W covered)",
   "pulled_common_mm3": 0.0,
   "pulled_distance_mm": 0.007071,
   "pulled_rise_mm": 0.282843,
   "screw": "iso7380-1-M5x12",
   "screw_common_beam_mm3": 0.0,
   "screw_common_body_mm3": 0.0,
   "screw_common_leg_mm3": 0.0,
   "screw_common_steel_mm3": 0.0,
   "screw_rule": "first L in [t + pocket bottom, t + depth] = [12, 14]",
   "seated_common_mm3": 0.0,
   "seated_distance_mm": 0.2,
   "section_area_mm2": 462.38,
   "section_volume_mm3": 18495.2,
   "steel_common_beam_mm3": 0.0,
   "steel_common_body_mm3": 0.0,
   "steel_nut": {
    "d": 5.0,
    "m": 2.7,
    "row": "iso4035-M5",
    "s_nom": 8.0
   },
   "stem_top_at_contact_mm": 0.207157,
   "thread": "M5",
   "tip_depth_mm": 7.0,
   "tree_sha": "90b257c863b101e2fca1355a"
  }
 }
}
''')
