"""Build the one-set JLCPCB assembly panel with KiKit's Python API."""

import math
from pathlib import Path

import pcbnew
from shapely.geometry import LineString, Point, box
from shapely.ops import nearest_points

from kikit.annotations import TabAnnotation
from kikit.common import fakeKiCADGui, fromDegrees, fromMm, toMm
from kikit.panelize import Panel, Origin
from kikit.panelize_ui_impl import dummyFramingSubstrate


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "panel" / "s100_panel.kicad_pcb"
RAIL_WIDTH = fromMm(5)
BOARD_TO_RAIL_GAP = fromMm(2)
TAB_WIDTH = fromMm(3)
MOUSEBITE_DRILL = fromMm(0.5)
MOUSEBITE_SPACING = fromMm(0.8)
MOUSEBITE_OFFSET = fromMm(0.25)
MOUSEBITE_PROLONGATION = fromMm(0.5)


def points_on_ring(ring):
    coords = list(ring.coords)
    return zip(coords, coords[1:])


def boundary_segments(geometry):
    if geometry.geom_type == "Polygon":
        rings = [geometry.exterior, *geometry.interiors]
    else:
        rings = [ring for polygon in geometry.geoms
                 for ring in [polygon.exterior, *polygon.interiors]]
    for ring in rings:
        for start, end in points_on_ring(ring):
            if start != end:
                yield LineString([start, end])


def inner_direction(polygon, edge, point):
    start, end = list(edge.coords)
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    normals = [(-dy / length, dx / length), (dy / length, -dx / length)]
    for distance in (0.01, 0.1, 0.5):
        for nx, ny in normals:
            sample = Point(
                point.x + nx * fromMm(distance),
                point.y + ny * fromMm(distance),
            )
            if polygon.contains(sample):
                return (nx, ny)

    interior = polygon.representative_point()
    dx, dy = interior.x - point.x, interior.y - point.y
    length = math.hypot(dx, dy)
    if length == 0:
        raise RuntimeError(f"Could not determine inward direction at {point.wkt}")
    return (dx / length, dy / length)


def add_tab(panel, source_index, target_geometry, anchor=None, max_gap=fromMm(2.5)):
    source = panel.substrates[source_index].substrates
    best = None
    anchor_point = (
        Point(fromMm(anchor[0]), fromMm(anchor[1])) if anchor else None
    )

    for source_edge in boundary_segments(source):
        for target_edge in boundary_segments(target_geometry):
            if anchor_point:
                source_point = nearest_points(anchor_point, source_edge)[1]
                target_point = nearest_points(source_point, target_edge)[1]
            else:
                source_point, target_point = nearest_points(source_edge, target_edge)
            distance = source_point.distance(target_point)
            if anchor and distance > max_gap:
                continue
            midpoint = Point(
                (source_point.x + target_point.x) / 2,
                (source_point.y + target_point.y) / 2,
            )
            anchor_distance = midpoint.distance(anchor_point) if anchor_point else 0
            candidate = (anchor_distance, distance, source_point, source_edge)
            if best is None or candidate[:2] < best[:2]:
                best = candidate

    if best is None:
        raise RuntimeError(
            f"No outline gap found for panel tab {source_index} near {anchor}"
        )

    anchor_distance, distance, point, edge = best
    if anchor and (anchor_distance > fromMm(6) or distance > max_gap):
        raise RuntimeError(
            f"No suitable tab gap near {anchor}: "
            f"nearest gap {toMm(distance):.2f} mm, "
            f"anchor offset {toMm(anchor_distance):.2f} mm"
        )

    direction = inner_direction(source, edge, point)
    panel.substrates[source_index].annotations.append(
        TabAnnotation(
            None,
            (point.x, point.y),
            direction,
            TAB_WIDTH,
            maxLength=fromMm(50),
        )
    )


def board_polygon(substrate):
    return substrate.substrates


def main():
    fakeKiCADGui()
    panel = Panel(str(OUTPUT))
    sources = [
        ("TREEA", ROOT / "tree" / "tree_a.kicad_pcb", 270, 77.11245, 56.99265),
        ("TREEB", ROOT / "tree" / "tree_b.kicad_pcb", 90, 88.2249, 107.9379),
        ("PLATE", ROOT / "plate" / "plate.kicad_pcb", 90, 170.07, 165.3),
        ("CTRL", ROOT / "controller" / "controller.kicad_pcb", 0, 207.92, 185.6),
    ]

    first_board = pcbnew.LoadBoard(str(sources[0][1]))
    panel.inheritDesignSettings(first_board)
    panel.inheritProperties(first_board)
    panel.inheritTitleBlock(first_board)
    panel.inheritLayerNames(first_board)

    for name, source, angle, x, y in sources:
        panel.appendBoard(
            str(source),
            pcbnew.VECTOR2I(fromMm(x), fromMm(y)),
            origin=Origin.Center,
            rotationAngle=fromDegrees(angle),
            tolerance=fromMm(6),
            refRenamer=lambda _index, ref, prefix=name: f"{prefix}_{ref}",
            inheritDrc=(name == "TREEA"),
        )

    for footprint in panel.board.GetFootprints():
        footprint.Reference().SetVisible(False)

    framing = {
        "framing": {
            "type": "frame",
            "hspace": BOARD_TO_RAIL_GAP,
            "vspace": BOARD_TO_RAIL_GAP,
        }
    }
    framing_substrates = dummyFramingSubstrate(panel.substrates, framing)
    panel.buildPartitionLineFromBB(framing_substrates, safeMargin=fromMm(0.5))

    # Mouse-bites join the trees and attach them to the frame.
    add_tab(panel, 0, board_polygon(panel.substrates[1]), anchor=(82, 82.465275))

    # Attach the tree pair to the frame.
    board_bounds = panel.boardsBBox()
    left_rail = next(
        substrate.substrates for substrate in framing_substrates
        if substrate.substrates.centroid.x < board_bounds[0]
    )
    add_tab(panel, 0, left_rail, anchor=(5, 71), max_gap=fromMm(5))

    tab_cuts = panel.buildTabsFromAnnotations(0)
    frame_cuts = panel.makeFrame(
        RAIL_WIDTH,
        RAIL_WIDTH,
        BOARD_TO_RAIL_GAP,
        BOARD_TO_RAIL_GAP,
        maxWidth=fromMm(250),
        maxHeight=fromMm(250),
    )

    plate_bounds = panel.substrates[2].substrates.bounds
    controller_bounds = panel.substrates[3].substrates.bounds
    vscore_y = max(plate_bounds[3], controller_bounds[3])
    if abs(plate_bounds[3] - controller_bounds[3]) > fromMm(0.01):
        raise RuntimeError(
            "The plate and controller must share a bottom edge for V-scoring"
        )
    if abs(board_bounds[3] - vscore_y) > fromMm(0.01):
        raise RuntimeError(
            "The V-score support strip must align with the plate/controller edge"
        )

    frame_bounds = panel.panelBBox()
    panel.appendSubstrate(box(
        board_bounds[0] - BOARD_TO_RAIL_GAP,
        board_bounds[3],
        board_bounds[2] + BOARD_TO_RAIL_GAP,
        board_bounds[3] + BOARD_TO_RAIL_GAP,
    ))
    panel.makeVCuts([
        LineString([(frame_bounds[0], vscore_y), (frame_bounds[2], vscore_y)]),
    ])

    panel.makeMouseBites(
        tab_cuts,
        MOUSEBITE_DRILL,
        MOUSEBITE_SPACING,
        MOUSEBITE_OFFSET,
        MOUSEBITE_PROLONGATION,
    )
    panel.makeMouseBites(
        list(frame_cuts[0]) + list(frame_cuts[1]),
        MOUSEBITE_DRILL,
        MOUSEBITE_SPACING,
        prolongation=MOUSEBITE_PROLONGATION,
    )

    panel.addCornerTooling(3, fromMm(3), fromMm(3), fromMm(2))
    minx, miny, maxx, maxy = panel.panelBBox()
    fiducials = [
        (minx + fromMm(2.5), (miny + maxy) / 2),
        (maxx - fromMm(2.5), (miny + maxy) / 2),
        ((minx + maxx) / 2, maxy - fromMm(2.5)),
    ]
    for index, (x, y) in enumerate(fiducials, start=1):
        panel.addFiducial(
            pcbnew.VECTOR2I(round(x), round(y)),
            fromMm(1),
            fromMm(2),
            ref=f"KiKit_FID_{index}",
        )

    panel.save(reconstructArcs=True, refillAllZones=True)
    rules_path = Path(panel.getDruFilepath())
    rules = rules_path.read_text(encoding="utf-8")
    for old_ref, new_ref in (
        ("JP1", "TREEA_JP1"),
        ("U8", "CTRL_U8"),
        ("U9", "CTRL_U9"),
    ):
        rules = rules.replace(
            f"memberOfFootprint('{old_ref}')",
            f"memberOfFootprint('{new_ref}')",
        )
    rules_path.write_text(rules, encoding="utf-8")
    if panel.hasErrors():
        details = "\n".join(
            f"({toMm(position.x):.2f}, {toMm(position.y):.2f}): {message}"
            for position, message in panel.errors
        )
        raise RuntimeError(f"KiKit reported panel errors:\n{details}")

    minx, miny, maxx, maxy = panel.panelBBox()
    print(
        f"Created {OUTPUT}\n"
        f"Panel size: {toMm(maxx - minx):.2f} x {toMm(maxy - miny):.2f} mm\n"
        f"Board count: {len(panel.substrates)}; tab cuts: {len(tab_cuts)}"
    )


if __name__ == "__main__":
    main()
