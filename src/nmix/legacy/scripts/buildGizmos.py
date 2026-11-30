from __future__ import print_function
from builtins import range
import os
import re
import nuke
#to enable creation of lightMix nodes
from mpc.nuke.compTools.comp.lightMix import build as _lightMixBuild
from mpc.nuke.compTools.comp.lightMix import _settings


def getGizmosPath():
	""" Determine path at which to install our lightMix/lightMult gizmos

		Returns:
			gizmosPath (str): path to gizmo install location
	"""
	scriptsPath = os.path.dirname(os.path.abspath(__file__))
	lightMixPath = os.path.dirname(scriptsPath)
	compPath = os.path.dirname(lightMixPath)
	pythonPath = os.path.dirname(compPath)
	compToolsPath = os.path.dirname(pythonPath)
	gizmosPath = os.path.join(compToolsPath, "gizmos")
	if os.path.exists(gizmosPath):
		return gizmosPath
	return None


def buildLightMultGizmo(gizmosPath):
	""" Builds the lightMult gizmo

		Args:
			gizmosPath (str): path to directory in which to build/install our gizmos
	"""
	if not os.path.exists(gizmosPath):
		return
	lightMultGizmoPath = os.path.join(gizmosPath, "lightMult.gizmo")
	lightMultNode = _lightMixBuild.createLightMixNode(numLights=_settings.LIGHTMIX_MAX_NUM_LIGHTS, type="lightMult", forceGroup=True)
	lightMultNode.setSelected(True)
	nuke.nodeCopy(lightMultGizmoPath)
	nuke.delete(lightMultNode)
	print("Wrote lightMult Group to: {0}.".format(lightMultGizmoPath))
	with open(lightMultGizmoPath, "r") as gizmoFile:
		gizmoFileLines = list(gizmoFile)
	replacedGroupWithGizmo = False
	for index, line in enumerate(gizmoFileLines):
		if re.search("^Group {\n$", line):
			gizmoFileLines[index] = re.sub("Group", "Gizmo", line)
			replacedGroupWithGizmo = True
			break
	# replace first line with proper shebang (nodeCopy uses a "set cut_paste_input ...")
	gizmoFileLines[0] = "#! /software/nuke/8.0v6/linux.centos5.x86_64/libnuke-8.0.v6.so -nx\n"
	gizmoFileLines[1] = "version 8.0 v6\n"
	# and also remove the corresponding push call
	gizmoFileLines.remove("push $cut_paste_input\n")
	gizmoFileLines.remove(" name lightMult\n")
	if not replacedGroupWithGizmo:
		print("Unable to replace lightMult Group with Gizmo.")
		return
	with open(lightMultGizmoPath, "w") as gizmoFile:
		gizmoFile.writelines(gizmoFileLines)
		print("Converted lightMult Group to Gizmo.")


def buildLightMixGroups(gizmosPath, type="lightMix"):
	""" Builds the many lightMix Groups
		-by prebuilding these Groups, we can immediately paste a lightMix, instead of rebuilding its inside each time

		Args:
			gizmosPath (str): path to directory in which to build/install our groups
	"""
	for i in range(2, _settings.LIGHTMIX_MAX_NUM_LIGHTS + 1):
		lightMixGizmoPath = os.path.join(gizmosPath, "{0}_{1}lights.gizmo".format(type, i))
		lightMixNode = _lightMixBuild.createLightMixNode(numLights=i, type=type, forceGroup=True)
		lightMixNode.setSelected(True)
		nuke.nodeCopy(lightMixGizmoPath)
		nuke.delete(lightMixNode)
		with open(lightMixGizmoPath, "r") as gizmoFile:
			gizmoFileLines = list(gizmoFile)
		# replace first line with proper shebang (nodeCopy uses a "set cut_paste_input ...")
		gizmoFileLines[0] = "#! /software/nuke/8.0v6/linux.centos5.x86_64/libnuke-8.0.v6.so -nx\n"
		gizmoFileLines[1] = "version 8.0 v6\n"
		# and also remove the corresponding push call
		gizmoFileLines.remove("push $cut_paste_input\n")
		gizmoFileLines.remove(" name {0}\n".format(type))
		with open(lightMixGizmoPath, "w") as gizmoFile:
			gizmoFile.writelines(gizmoFileLines)
			print("Wrote {0} Group to: {1}".format(type, lightMixGizmoPath))


def buildGizmos():
	""" Automates builds/install of lightMix/lightMult as Groups/Gizmos
	    -allows dev to quickly tweak build code, then rebuild gizmos without having to open Nuke GUI
	"""
	gizmosPath = getGizmosPath()
	if not gizmosPath:
		return 1
	lightMixGizmosPath = os.path.join(gizmosPath, "lightMix")
	lightMixFurGizmosPath = os.path.join(gizmosPath, "lightMixFur")
	for path in (gizmosPath, lightMixGizmosPath, lightMixFurGizmosPath):
		if not os.path.exists(path):
			os.makedirs(path)
	print("\nAbout to write lightMult Gizmos to:", gizmosPath)
	buildLightMultGizmo(gizmosPath)
	print("\nAbout to write lightMix Groups to:", lightMixGizmosPath)
	buildLightMixGroups(lightMixGizmosPath)
	print("\nAbout to write lightMixFur Groups to:", lightMixFurGizmosPath)
	buildLightMixGroups(lightMixFurGizmosPath, type="lightMixFur")
	return 0


if __name__ == "__main__":
	import sys
	sys.exit(buildGizmos())