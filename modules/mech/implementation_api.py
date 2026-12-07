"""Read-only implementation library and pinned native assets.

SUPERSEDED (2026-11-27): the parts library now lives on the object tree - MechLibrary* / MechImplementation* rows
listed by mech-run-library-refresh, downloads through mech-run-library-definition / mech-run-library-asset
(custom/library_rows), page /display/mech-library. custom/library_rows_selftest runs this door's suite unchanged
against those analyses. Kept, still routed, until Dustin rules on removing it.
"""
import os
from pathlib import Path
from objectTreeDecorators import treeObject, treeObjectInit
from .custom.implementation_groups import load_library, _id
from .custom.chassis.representation_bindings import _file


class PartImplementationsAPI(treeObject):
    @treeObjectInit
    def __init__(self,polServer=None,manager=None):
        self.polServer=polServer
        if polServer is not None:
            polServer.falconServer.add_route('/api/mech/implementations',self,suffix='library')
            polServer.falconServer.add_route('/api/mech/implementations/{group_id}/assets/{implementation_id}',self,suffix='asset')

    def _library(self):
        configured=os.environ.get('POLARI_PART_IMPLEMENTATIONS_DIR','')
        if not configured:return None,dict(ok=True,configured=False,groups=[])
        root=Path(configured).resolve();result=load_library(root)
        for group in result['groups']:
            for node in group['implementations']:
                if 'asset' in node:
                    node['download_url']='/api/mech/implementations/'+group['id']+'/assets/'+node['id']
        return root,result

    def on_get_library(self,request,response):
        try:
            _,response.media=self._library()
        except (ValueError,OSError,KeyError,TypeError) as exc:
            response.status='503 Service Unavailable'
            response.media=dict(ok=False,error='Implementation library is unavailable or failed integrity validation.')

    def on_get_asset(self,request,response,group_id,implementation_id):
        try:
            _id(group_id);_id(implementation_id)
            root,library=self._library()
            group=next((g for g in library['groups'] if g['id']==group_id),None)
            node=next((n for n in group['implementations'] if n['id']==implementation_id),None) if group else None
            if not root or not node or 'asset' not in node:
                response.status='404 Not Found';response.media=dict(ok=False,error='Native implementation asset not found.');return
            path=_file(root,node['asset'])
            response.data=path.read_bytes()
            response.content_type='application/octet-stream'
            extension='.step' if node['asset']['format']=='STEP' else '.FCStd'
            response.set_header('Content-Disposition','attachment; filename="'+group_id+'-'+implementation_id+extension+'"')
            response.set_header('ETag','"'+node['asset']['sha256']+'"')
        except (ValueError,OSError,KeyError,TypeError):
            response.status='503 Service Unavailable'
            response.media=dict(ok=False,error='Implementation asset is unavailable or failed integrity validation.')
