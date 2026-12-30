"""
@module materialsScience.multibody_asset_api

GET /api/multibody/{model}/asset/{asset} - one mesh file of a MultibodyModelDefinition's world, for the 3D views that
draw a body with the SAME mesh MuJoCo ran (materialsScience.multibody_views: display_json.meshes[].url). The meshes are
the ones mech's FreeCAD build writes (one shared mesh across systems, Dustin 2026-12-21).

Only a file the model's own world declares is served: `asset` must be a key of world_json.assets (the name the MJCF's
<mesh file=...> uses), its path must end in .stl and be a file on disk. Anything else is a 404 naming why. The bytes
are sent as they are (binary STL: what MuJoCo was given).

@consumers polariServer (constructed with the other endpoints)
"""
import json
import os

from objectTreeDecorators import treeObject, treeObjectInit


def resolve_asset(manager, model, asset):
    """-> (path, None) or (None, why). Pure: reads manager.objectTables only."""
    t = (getattr(manager, 'objectTables', None) or {}).get('MultibodyModelDefinition') or {}
    row = next((r for r in (t.values() if isinstance(t, dict) else t) if getattr(r, 'name', None) == model), None)
    if row is None:
        return None, "no MultibodyModelDefinition named '%s'" % model
    try:
        assets = (json.loads(getattr(row, 'world_json', '') or '{}') or {}).get('assets') or {}
    except ValueError:
        return None, "model '%s' has malformed world_json" % model
    if asset not in assets:
        return None, "model '%s' declares no asset '%s'" % (model, asset)
    path = str(assets[asset])
    if not path.lower().endswith('.stl'):
        return None, "asset '%s' is not an .stl file" % asset
    if not os.path.isfile(path):
        return None, "asset '%s' is not on this server's disk" % asset
    return path, None


class MultibodyAssetAPI(treeObject):
    @treeObjectInit
    def __init__(self, polServer):
        self.polServer = polServer
        self.apiName = '/api/multibody'
        if polServer is not None:
            polServer.falconServer.add_route('/api/multibody/{model}/asset/{asset}', self, suffix='asset')

    def on_get_asset(self, request, response, model, asset):
        import falcon                                    # the server's; resolve_asset stays importable without it
        path, why = resolve_asset(self.manager, model, asset)
        if path is None:
            response.status = falcon.HTTP_404
            response.media = {'success': False, 'error': why}
            return
        with open(path, 'rb') as f:
            response.data = f.read()
        response.content_type = 'model/stl'
        response.set_header('Cache-Control', 'max-age=3600')
        response.status = falcon.HTTP_200
