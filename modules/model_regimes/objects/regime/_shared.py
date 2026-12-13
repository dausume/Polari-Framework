"""
@module model_regimes.objects.regime._shared
Vocabularies of the model_regimes rows (arc mrg, D-mrg-7..14).
"""
MODEL_TYPES = ('baseline', 'correction', 'replacement')
THRESHOLD_TYPES = ('calculated-crossover', 'representative-property', 'engineering-heuristic')
VALIDATION = ('heuristic', 'literature', 'measured')
CATEGORIES = ('conductor', 'magnetic', 'thermal', 'geometry', 'manufacturing', 'material-scale')
SOLVER_TARGETS = {'S0': 0.20, 'S1': 0.10, 'S2': 0.05, 'S3': 0.02, 'S4': 0.01, 'S5': 0.005}
