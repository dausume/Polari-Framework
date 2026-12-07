"""Stateless customization schema and preview; persistence remains catalog CRUDE.

No arbitrary generator imports or FreeCAD execution in the request handler.
"""
import json
from objectTreeDecorators import treeObject, treeObjectInit
from .custom.parametric_parts import family_schemas, preview


class ParametricPartsAPI(treeObject):
    @treeObjectInit
    def __init__(self, polServer=None, manager=None):
        self.polServer=polServer
        if polServer is not None:
            polServer.falconServer.add_route('/api/mech/parametric/families',self,suffix='families')
            polServer.falconServer.add_route('/api/mech/parametric/preview',self,suffix='preview')
            polServer.falconServer.add_route('/api/mech/parametric/generate',self,suffix='generate')

    def on_get_families(self,request,response):
        response.media=dict(ok=True,families=family_schemas())

    def on_post_preview(self,request,response):
        try:
            raw=request.bounded_stream.read(65537)
            if len(raw)>65536:raise ValueError('Recipe payload exceeds 64 KiB')
            body=json.loads(raw)
            if not isinstance(body,dict) or not set(body)<= {'recipe','resolution'} or 'recipe' not in body:
                raise ValueError('Expected recipe and optional resolution')
            response.media=preview(body['recipe'],body.get('resolution',24))
        except (ValueError,TypeError,KeyError) as exc:
            response.status='400 Bad Request';response.media=dict(ok=False,error=str(exc))

    def on_post_generate(self,request,response):
        from .custom.cad_generation import generate
        try:
            raw=request.bounded_stream.read(65537)
            if len(raw)>65536:raise ValueError('Recipe payload exceeds 64 KiB')
            body=json.loads(raw)
            if not isinstance(body,dict) or set(body)!={'recipe'}:
                raise ValueError('Expected recipe only')
            response.media=generate(body['recipe'])
            if not response.media.get('ok'):
                response.status='502 Bad Gateway' if response.media.get('status')=='invalid-worker-output' else '503 Service Unavailable'
        except (ValueError,TypeError,KeyError) as exc:
            response.status='400 Bad Request';response.media=dict(ok=False,error=str(exc))
