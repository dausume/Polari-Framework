"""
@module electronics

The Electronics bench as ONE app, as data (ea-1, AI-Notes/plans/ELECTRONICS_APP_PLAN.md): the app is the manifest
(`polari-app.json`), its pieces are the modules it requires, its engines are the six worker tiles of the isle catalog
(board, scope, formal, esp, pcb, bridge). This module adds no object, no door and no compute of its own, so an instance
that lists it gains nothing but the name: what makes the bench work is the module set the manifest names, and module
health calls the app online only where the instance carries that whole set (it names what is missing). The launcher
and the menu come from the `electronics` row of the Polari apps (`polariapps.apps_seed`), whose name equals this
module's on purpose; the catalog shows that row as an app that can be installed as a launcher, with the instance (or
instances) that still have to carry its modules.
"""
