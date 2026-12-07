"""Mechanical assembly app: endpoint constructor named by polari-app.json `endpoints` (sap-3 manifest admission)."""
from .mechanical_api import MechanicalAppAPI


def construct_mechanical_endpoints(polServer):
    return MechanicalAppAPI(polServer)
