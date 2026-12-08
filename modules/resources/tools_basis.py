"""
@module resources.tools_basis

Installed tools per device (iwd-7a): the index of the row class and the three analyses that fill and read it.

  NodeInstalledTool            one program installed on one device, as last looked for there
  resources-tools-wanted       which programs the loaded manifests name (requires.engines, kind 'system')
  resources-tools-record       a reading taken on a device -> NodeInstalledTool rows
  resources-tools-list         the rows as they stand, for one device or for all

@consumers
  - polariServer.defClassList (auto-CRUDE + persistence)
  - resources.custom.installed_tools (the analyses; `installed_tool` is the lookup code uses)
  - polari-cli scripts/resources.sh (`pol resources tools`)
"""
from resources.objects.inventory.NodeInstalledTool import NodeInstalledTool  # noqa: F401
