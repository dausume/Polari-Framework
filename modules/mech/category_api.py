"""Mechanical category pages: static registry plus optional pinned definition data.

SUPERSEDED (2026-11-27): the parts library now lives on the object tree - MechLibrary* / MechImplementation* rows
listed by mech-run-library-refresh, downloads through mech-run-library-definition / mech-run-library-asset
(custom/library_rows), page /display/mech-library. custom/library_rows_selftest runs this door's suite unchanged
against those analyses. Kept, still routed, until Dustin rules on removing it.
"""
import os
from objectTreeDecorators import treeObject,treeObjectInit
from .custom.mechanical_categories import categories,definition_asset


class MechanicalCategoriesAPI(treeObject):
    @treeObjectInit
    def __init__(self,polServer=None,manager=None):
        self.polServer=polServer
        if polServer is not None:
            polServer.falconServer.add_route('/api/mech/part-categories',self,suffix='categories')
            polServer.falconServer.add_route('/api/mech/part-categories/{category_id}/definitions/{definition_id}',self,suffix='definition')

    def on_get_categories(self,request,response):
        try:response.media=categories(os.environ.get('POLARI_MECHANICAL_LIBRARY_DIR') or None)
        except (ValueError,TypeError,KeyError,AttributeError,OSError):
            response.status='503 Service Unavailable';response.media=dict(ok=False,error='Mechanical source catalog unavailable or failed validation.')

    def on_get_definition(self,request,response,category_id,definition_id):
        try:
            root=os.environ.get('POLARI_MECHANICAL_LIBRARY_DIR')
            if not root:raise KeyError('No mechanical definition package configured')
            path=definition_asset(root,category_id,definition_id)
            response.data=path.read_bytes();response.content_type='application/json'
            response.set_header('Content-Disposition','attachment; filename="'+definition_id+'.json"')
        except KeyError:
            response.status='404 Not Found';response.media=dict(ok=False,error='Mechanical definition not found.')
        except (ValueError,TypeError,AttributeError,OSError):
            response.status='503 Service Unavailable';response.media=dict(ok=False,error='Mechanical definition failed validation.')
