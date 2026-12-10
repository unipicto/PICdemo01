"""Fusion script: open pcb/assembly.step as a new design, name the parts, save pcb/assembly.f3d.

Sent to a running Fusion through its MCP server's script tool (see docs/hardware.md);
it can also be pasted into Fusion's own script editor. HERE is filled in by the sender.
"""
import adsk.core
import adsk.fusion

HERE = "@HERE@"


def run(_context: str):
    app = adsk.core.Application.get()
    doc = app.importManager.importToNewDocument(app.importManager.createSTEPImportOptions(HERE + "/assembly.step"))
    design = adsk.fusion.Design.cast(app.activeProduct)
    root = design.rootComponent
    box = root.boundingBox
    print("document:", doc.name, "- occurrences:", root.allOccurrences.count, "- bodies in root:", root.bRepBodies.count)
    print("size mm: %.1f x %.1f x %.1f" % tuple(10 * (box.maxPoint.asArray()[i] - box.minPoint.asArray()[i]) for i in range(3)))
    design.exportManager.execute(design.exportManager.createFusionArchiveExportOptions(HERE + "/assembly.f3d"))
    app.activeViewport.fit()
    print("saved assembly.f3d")
