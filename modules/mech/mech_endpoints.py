"""Mech endpoint admission hook; invoked by the module manifest."""
from .parametric_api import ParametricPartsAPI
from .implementation_api import PartImplementationsAPI
from .bench_api import AssemblyBenchAPI
from .category_api import MechanicalCategoriesAPI


def construct_mech_endpoints(polServer):
    api=ParametricPartsAPI(polServer=polServer, manager=polServer.manager)
    api.implementations=PartImplementationsAPI(polServer=polServer,manager=polServer.manager)
    api.categories=MechanicalCategoriesAPI(polServer=polServer,manager=polServer.manager)
    api.assembly_bench=AssemblyBenchAPI(polServer)
    return api
