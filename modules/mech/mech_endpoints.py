"""Mech endpoint admission hook; invoked by the module manifest."""
from .parametric_api import ParametricPartsAPI


def construct_mech_endpoints(polServer):
    return ParametricPartsAPI(polServer=polServer, manager=polServer.manager)
