FeatureScript 3132;
import(path : "onshape/std/common.fs", version : "3132.0");

// {{GENERATED_HEADER}}
//
// Rod jig for {{BINDING_NAME}}: separate toe and heel drill jigs that clip onto two round rods
// (hook onto the right rod, swing down onto the left).
// World axes: X across the ski, Y along the ski (+ toward the tip), Z up.
// Every position below is computed by the Python generator from the binding's TOML record and the
// rod jig design file; this feature only builds solids from those numbers.

// Jig design parameters (mm)
const JIG = {{JIG_MAP}};

// Per-piece layout (mm), relative to each piece's datum.
//   holes: [x, y] hole centres   min_front/min_rear: block must reach at least this far (marks, window, rest)
//   window: [width, length] centred on the datum
//   deboss_rects: [x0, y0, x1, y1] cut from the top   wall_rects: [x0, y0, x1, y1] cut full height down the window walls
//   deboss_labels / front_text: [text, x0, y0, x1, y1]
const LAYOUT = {{LAYOUT_MAP}};

const PRESS_FIT_HOLE_BOUNDS = { (millimeter) : [1, {{press_fit_hole_diameter}}, 50] } as LengthBoundSpec;
const PRINTED_HOLE_BOUNDS = { (millimeter) : [1, {{printed_hole_diameter}}, 50] } as LengthBoundSpec;
const CONE_HEIGHT_BOUNDS = { (millimeter) : [0, {{printed_cone_height}}, 100] } as LengthBoundSpec;
const BLOCK_MARGIN_BOUNDS = { (millimeter) : [0, {{block_margin}}, 500] } as LengthBoundSpec;

export enum BushingType
{
    annotation { "Name" : "Press-fit bushings" }
    PRESS_FIT,
    annotation { "Name" : "Printed bushings" }
    PRINTED
}

annotation { "Feature Type Name" : "{{FEATURE_NAME}}", "Feature Type Description" : "Toe and heel drill jigs for {{BINDING_NAME}} on the rod jig" }
export const rodJig = defineFeature(function(context is Context, id is Id, definition is map)
    precondition
    {
        annotation { "Name" : "Bushings" }
        definition.bushing_type is BushingType;
        if (definition.bushing_type == BushingType.PRESS_FIT)
        {
            annotation { "Name" : "Bushing hole diameter" }
            isLength(definition.bushing_hole_diameter, PRESS_FIT_HOLE_BOUNDS);
        }
        else
        {
            annotation { "Name" : "Guide hole diameter" }
            isLength(definition.guide_hole_diameter, PRINTED_HOLE_BOUNDS);
            annotation { "Name" : "Cone height above jig" }
            isLength(definition.cone_height, CONE_HEIGHT_BOUNDS);
        }
        annotation { "Group Name" : "Block length (from outermost hole centres)", "Collapsed By Default" : true }
        {
            annotation { "Name" : "Toe jig: front" }
            isLength(definition.toe_front_margin, BLOCK_MARGIN_BOUNDS);
            annotation { "Name" : "Toe jig: rear" }
            isLength(definition.toe_rear_margin, BLOCK_MARGIN_BOUNDS);
            annotation { "Name" : "Heel jig: front" }
            isLength(definition.heel_front_margin, BLOCK_MARGIN_BOUNDS);
            annotation { "Name" : "Heel jig: rear" }
            isLength(definition.heel_rear_margin, BLOCK_MARGIN_BOUNDS);
        }
        annotation { "Name" : "Alignment windows", "Default" : true }
        definition.windows is boolean;
        annotation { "Name" : "Heel rest" }
        definition.heel_rest is boolean;
        annotation { "Name" : "Show rods", "Default" : true }
        definition.show_rods is boolean;
        annotation { "Name" : "Fit-check plates" }
        definition.fit_plates is boolean;
    }
    {
        const J = JIG;
        const mm = millimeter;
        const R = J.rod_diameter / 2;
        const Rx = J.rod_spacing / 2;
        const b = R + J.floor_below_rod; // flat bottom below the rod axis
        const topZ = J.profile_height - b;
        const printed = definition.bushing_type == BushingType.PRINTED;

        const settings = {
                "printed" : printed,
                "holeDiameter" : printed ? definition.guide_hole_diameter : definition.bushing_hole_diameter,
                "coneHeight" : printed ? definition.cone_height : 0 * mm,
                "windows" : definition.windows,
                "b" : b,
                "topZ" : topZ };

        if (printed && definition.guide_hole_diameter >= J.printed_cone_top_diameter)
            throw regenError("Guide hole must be smaller than the cone top diameter (" ~ toString(J.printed_cone_top_diameter / mm) ~ " mm)", ["guide_hole_diameter"]);
        if (definition.windows && definition.heel_rest)
            throw regenError("The heel rest covers the heel alignment window: turn one of them off", ["heel_rest", "windows"]);
        // Each block end must fully support the bushing (or the printed cone base) of the outermost hole row
        const minMargin = printed ? J.printed_cone_base_diameter / 2 : definition.bushing_hole_diameter / 2 + J.min_wall;
        for (var key in ["toe_front_margin", "toe_rear_margin", "heel_front_margin", "heel_rear_margin"])
        {
            if (definition[key] < minMargin)
                throw regenError("Block length must be at least " ~ toString(roundToPrecision(minMargin / mm, 2)) ~ " mm beyond the hole centres", [key]);
        }

        if (definition.show_rods)
        {
            for (var side in [-1, 1])
            {
                fCylinder(context, id + ("rod" ~ (side > 0 ? "R" : "L")), {
                            "bottomCenter" : vector(side * Rx, -J.rod_length / 2, 0 * mm),
                            "topCenter" : vector(side * Rx, J.rod_length / 2, 0 * mm),
                            "radius" : R });
            }
        }

        const toeDatumY = J.layout_spacing / 2;
        const heelDatumY = -J.layout_spacing / 2;
        buildPiece(context, id + "toe", J, LAYOUT.toe, toeDatumY, settings, definition.toe_front_margin, definition.toe_rear_margin,
            false, "Toe jig");
        buildPiece(context, id + "heel", J, LAYOUT.heel, heelDatumY, settings, definition.heel_front_margin, definition.heel_rear_margin,
            definition.heel_rest, "Heel jig");

        if (definition.fit_plates)
        {
            buildFitPlate(context, id + "toePlate", J, LAYOUT.toe.holes, toeDatumY, "Toe fit plate");
            buildFitPlate(context, id + "heelPlate", J, LAYOUT.heel.holes, heelDatumY, "Heel fit plate");
        }
    }, {
            bushing_type : BushingType.PRESS_FIT,
            bushing_hole_diameter : {{press_fit_hole_diameter}} * millimeter,
            guide_hole_diameter : {{printed_hole_diameter}} * millimeter,
            cone_height : {{printed_cone_height}} * millimeter,
            toe_front_margin : {{block_margin}} * millimeter,
            toe_rear_margin : {{block_margin}} * millimeter,
            heel_front_margin : {{block_margin}} * millimeter,
            heel_rear_margin : {{block_margin}} * millimeter,
            windows : true,
            heel_rest : false,
            show_rods : true,
            fit_plates : false
        });

// [x, y] in mm, relative to a datum at datumY -> world 2D vector
function at(p is array, datumY is ValueWithUnits) returns Vector
{
    return vector(p[0] * millimeter, p[1] * millimeter + datumY);
}

function arcMid(center is Vector, radius is ValueWithUnits, a0 is number, a1 is number) returns Vector
{
    const a = (a0 + a1) / 2;
    return center + radius * vector(cos(a * radian), sin(a * radian));
}

function ang(center is Vector, p is Vector) returns number
{
    return atan2(p[1] - center[1], p[0] - center[0]) / radian;
}

// One jig piece: saddle profile, printed cones, raised text, optional heel rest; then all cuts in one boolean.
// The block runs from frontMargin ahead of the front hole row to rearMargin behind the rear row, extended if needed
// to hold the window, marks and heel rest.
function buildPiece(context is Context, id is Id, J is map, piece is map, datumY is ValueWithUnits, settings is map,
    frontMargin is ValueWithUnits, rearMargin is ValueWithUnits, heelRest is boolean, name is string)
{
    const mm = millimeter;
    const b = settings.b;
    const topZ = settings.topZ;
    var maxHoleY = piece.holes[0][1] * mm;
    var minHoleY = maxHoleY;
    for (var h in piece.holes)
    {
        maxHoleY = max(maxHoleY, h[1] * mm);
        minHoleY = min(minHoleY, h[1] * mm);
    }
    const yFront = datumY + max(maxHoleY + frontMargin, piece.min_front * mm);
    const yRear = datumY + min(minHoleY - rearMargin, piece.min_rear * mm);
    const edgeX = J.rod_spacing / 2 + J.side_margin;

    const body = buildProfile(context, id, J, yFront, yRear, b, topZ);

    // Printed bushings: cone bosses around each hole
    var adds = [body];
    if (settings.printed)
    {
        for (var i = 0; i < size(piece.holes); i += 1)
        {
            const c = at(piece.holes[i], datumY);
            fCone(context, id + ("cone" ~ i), {
                        "bottomCenter" : vector(c[0], c[1], topZ - 0.5 * mm),
                        "topCenter" : vector(c[0], c[1], topZ + settings.coneHeight),
                        "bottomRadius" : J.printed_cone_base_diameter / 2,
                        "topRadius" : J.printed_cone_top_diameter / 2 });
            adds = append(adds, qCreatedBy(id + ("cone" ~ i), EntityType.BODY));
        }
    }
    if (piece.front_text != undefined)
        adds = append(adds, raisedText(context, id + "raised", J, piece.front_text, datumY, topZ));
    if (heelRest)
        adds = append(adds, heelRestBody(context, id + "rest", J, datumY, topZ));
    if (size(adds) > 1) // nothing to add for e.g. a press-fit heel piece without the rest; a 1-body union fails
        opBoolean(context, id + "add", { "tools" : qUnion(adds), "operationType" : BooleanOperationType.UNION });

    // Cuts
    var tools = [];
    const holeTop = topZ + settings.coneHeight + 5 * mm;
    for (var i = 0; i < size(piece.holes); i += 1)
    {
        const c = at(piece.holes[i], datumY);
        fCylinder(context, id + ("hole" ~ i), {
                    "bottomCenter" : vector(c[0], c[1], -b - 5 * mm),
                    "topCenter" : vector(c[0], c[1], holeTop),
                    "radius" : settings.holeDiameter / 2 });
        tools = append(tools, qCreatedBy(id + ("hole" ~ i), EntityType.BODY));
    }
    // Debossed arrows on both side edges pointing at the datum line (always cut, with or without windows)
    tools = append(tools, debossArrows(context, id + "arrows", J, datumY, edgeX, topZ));

    if (settings.windows)
    {
        tools = append(tools, windowTool(context, id + "window", J, piece, datumY, b, topZ));
        for (var i = 0; i < size(piece.deboss_rects); i += 1)
        {
            const r = piece.deboss_rects[i];
            fCuboid(context, id + ("deboss" ~ i), {
                        "corner1" : vector(r[0] * mm, r[1] * mm + datumY, topZ - J.deboss_depth),
                        "corner2" : vector(r[2] * mm, r[3] * mm + datumY, topZ + 1 * mm) });
            tools = append(tools, qCreatedBy(id + ("deboss" ~ i), EntityType.BODY));
        }
        for (var i = 0; i < size(piece.wall_rects); i += 1)
        {
            const r = piece.wall_rects[i];
            fCuboid(context, id + ("wall" ~ i), {
                        "corner1" : vector(r[0] * mm, r[1] * mm + datumY, -b - 1 * mm),
                        "corner2" : vector(r[2] * mm, r[3] * mm + datumY, topZ + 1 * mm) });
            tools = append(tools, qCreatedBy(id + ("wall" ~ i), EntityType.BODY));
        }
        if (size(piece.deboss_labels) > 0)
            tools = append(tools, debossText(context, id + "labels", J, piece.deboss_labels, datumY, topZ));
    }
    opBoolean(context, id + "cut", { "tools" : qUnion(tools), "targets" : body, "operationType" : BooleanOperationType.SUBTRACTION });
    setProperty(context, { "entities" : body, "propertyType" : PropertyType.NAME, "value" : name });
}

// Saddle cross-section in the XZ plane at yRear, extruded forward to yFront.
function buildProfile(context is Context, id is Id, J is map, yFront is ValueWithUnits, yRear is ValueWithUnits,
    b is ValueWithUnits, topZ is ValueWithUnits) returns Query
{
    const R = J.rod_diameter / 2;
    const D = J.rod_spacing;
    const Rx = D / 2;
    const m = J.side_margin;
    const h = J.hook_offset;
    const zero = 0 * meter;

    // sketch x = world X, sketch y = world Z
    const sk = newSketchOnPlane(context, id + "profileSketch", {
                "sketchPlane" : plane(vector(zero, yRear, zero), vector(0, -1, 0), vector(1, 0, 0)) });
    const C = vector(Rx, zero); // right rod centre
    const hz = sqrt(R * R - h * h);
    const P1 = vector(Rx + h, -hz); // hook tip
    const P2 = vector(Rx - h, hz); // diametrically opposite P1
    const swingEnd = vector(P1[0] - 2 * R, P1[1]);
    const A = vector(swingEnd[0], -R);
    const ri = D - R;
    const ro = D + R;
    const Q = vector(Rx - sqrt(ri * ri - R * R), -R);
    const Q2 = vector(Rx - sqrt(ro * ro - b * b), -b);
    const L0 = vector(-Rx + R, zero);
    const L1 = vector(-Rx - R, zero);

    skArc(sk, "rodR", { "start" : P1, "mid" : arcMid(C, R, ang(C, P1), ang(C, P2)), "end" : P2 });
    skArc(sk, "swing", { "start" : P2, "mid" : arcMid(P1, 2 * R, ang(P1, P2), PI), "end" : swingEnd });
    skLineSegment(sk, "l1", { "start" : swingEnd, "end" : A });
    skLineSegment(sk, "l2", { "start" : A, "end" : Q });
    skArc(sk, "inner", { "start" : Q, "mid" : arcMid(C, ri, ang(C, Q) + (ang(C, Q) < 0 ? 2 * PI : 0), PI), "end" : L0 });
    skArc(sk, "rodL", { "start" : L0, "mid" : vector(-Rx, R), "end" : L1 });
    skArc(sk, "outer", { "start" : L1, "mid" : arcMid(C, ro, PI, ang(C, Q2) + (ang(C, Q2) < 0 ? 2 * PI : 0)), "end" : Q2 });
    skLineSegment(sk, "l3", { "start" : Q2, "end" : vector(-Rx - m, -b) });
    skLineSegment(sk, "l4", { "start" : vector(-Rx - m, -b), "end" : vector(-Rx - m, topZ) });
    skLineSegment(sk, "l5", { "start" : vector(-Rx - m, topZ), "end" : vector(Rx + m, topZ) });
    skLineSegment(sk, "l6", { "start" : vector(Rx + m, topZ), "end" : vector(Rx + m, -b) });
    skLineSegment(sk, "l7", { "start" : vector(Rx + m, -b), "end" : vector(Rx + h, -b) });
    skLineSegment(sk, "l8", { "start" : vector(Rx + h, -b), "end" : P1 });
    skSolve(sk);

    opExtrude(context, id + "profile", {
                "entities" : qSketchRegion(id + "profileSketch"),
                "direction" : vector(0, 1, 0),
                "endBound" : BoundingType.BLIND,
                "endDepth" : yFront - yRear });
    opDeleteBodies(context, id + "delProfileSketch", { "entities" : qCreatedBy(id + "profileSketch", EntityType.BODY) });
    return qCreatedBy(id + "profile", EntityType.BODY);
}

// Raised text on the top face; returns the new body.
function raisedText(context is Context, id is Id, J is map, t is array, datumY is ValueWithUnits, topZ is ValueWithUnits) returns Query
{
    const sk = newSketchOnPlane(context, id + "sketch", { "sketchPlane" : plane(vector(0 * meter, 0 * meter, topZ), vector(0, 0, 1)) });
    skText(sk, "text", {
                "text" : t[0],
                "fontName" : "OpenSans-Regular.ttf",
                "firstCorner" : at([t[1], t[2]], datumY),
                "secondCorner" : at([t[3], t[4]], datumY) });
    skSolve(sk);
    opExtrude(context, id + "extrude", {
                "entities" : qSketchRegion(id + "sketch"),
                "direction" : vector(0, 0, 1),
                "endBound" : BoundingType.BLIND,
                "endDepth" : J.raised_height });
    opDeleteBodies(context, id + "delSketch", { "entities" : qCreatedBy(id + "sketch", EntityType.BODY) });
    return qCreatedBy(id + "extrude", EntityType.BODY);
}

// 50 degree arrowheads on both side edges pointing at the datum line; returns cutting tools.
function debossArrows(context is Context, id is Id, J is map, datumY is ValueWithUnits, edgeX is ValueWithUnits,
    topZ is ValueWithUnits) returns Query
{
    const lift = 0.1 * millimeter;
    const over = 0.5 * millimeter; // run past the side face so the arrow opens cleanly onto the edge
    const sk = newSketchOnPlane(context, id + "sketch", { "sketchPlane" : plane(vector(0 * meter, 0 * meter, topZ + lift), vector(0, 0, 1)) });
    const depth = J.arrow_depth;
    const slope = tan(25 * degree);
    for (var s in [-1, 1])
    {
        const tag = s > 0 ? "R" : "L";
        const half = (depth + over) * slope;
        const base0 = vector(s * (edgeX + over), datumY - half);
        const base1 = vector(s * (edgeX + over), datumY + half);
        const tip = vector(s * (edgeX - depth), datumY);
        skLineSegment(sk, "a" ~ tag ~ "0", { "start" : base0, "end" : tip });
        skLineSegment(sk, "a" ~ tag ~ "1", { "start" : tip, "end" : base1 });
        skLineSegment(sk, "a" ~ tag ~ "2", { "start" : base1, "end" : base0 });
    }
    skSolve(sk);
    opExtrude(context, id + "extrude", {
                "entities" : qSketchRegion(id + "sketch"),
                "direction" : vector(0, 0, -1),
                "endBound" : BoundingType.BLIND,
                "endDepth" : J.deboss_depth + lift });
    opDeleteBodies(context, id + "delSketch", { "entities" : qCreatedBy(id + "sketch", EntityType.BODY) });
    return qCreatedBy(id + "extrude", EntityType.BODY);
}

// Through-window: rounded rectangle centred on the datum.
function windowTool(context is Context, id is Id, J is map, piece is map, datumY is ValueWithUnits, b is ValueWithUnits,
    topZ is ValueWithUnits) returns Query
{
    const mm = millimeter;
    const w = piece.window[0] * mm / 2;
    const l = piece.window[1] * mm / 2;
    const r = J.window_corner_radius;
    const k = 0.5 * sqrt(2);
    const y = datumY;
    const sk = newSketchOnPlane(context, id + "sketch", { "sketchPlane" : plane(vector(0 * mm, 0 * mm, -b - 1 * mm), vector(0, 0, 1)) });
    skLineSegment(sk, "s", { "start" : vector(-w + r, y - l), "end" : vector(w - r, y - l) });
    skArc(sk, "c0", { "start" : vector(w - r, y - l), "mid" : vector(w - r + k * r, y - l + r - k * r), "end" : vector(w, y - l + r) });
    skLineSegment(sk, "e", { "start" : vector(w, y - l + r), "end" : vector(w, y + l - r) });
    skArc(sk, "c1", { "start" : vector(w, y + l - r), "mid" : vector(w - r + k * r, y + l - r + k * r), "end" : vector(w - r, y + l) });
    skLineSegment(sk, "n", { "start" : vector(w - r, y + l), "end" : vector(-w + r, y + l) });
    skArc(sk, "c2", { "start" : vector(-w + r, y + l), "mid" : vector(-w + r - k * r, y + l - r + k * r), "end" : vector(-w, y + l - r) });
    skLineSegment(sk, "wl", { "start" : vector(-w, y + l - r), "end" : vector(-w, y - l + r) });
    skArc(sk, "c3", { "start" : vector(-w, y - l + r), "mid" : vector(-w + r - k * r, y - l + r - k * r), "end" : vector(-w + r, y - l) });
    skSolve(sk);
    opExtrude(context, id + "extrude", {
                "entities" : qSketchRegion(id + "sketch"),
                "direction" : vector(0, 0, 1),
                "endBound" : BoundingType.BLIND,
                "endDepth" : J.profile_height + 2 * mm });
    opDeleteBodies(context, id + "delSketch", { "entities" : qCreatedBy(id + "sketch", EntityType.BODY) });
    return qCreatedBy(id + "extrude", EntityType.BODY);
}

// Debossed text tools, cut down from the top face.
function debossText(context is Context, id is Id, J is map, labels is array, datumY is ValueWithUnits, topZ is ValueWithUnits) returns Query
{
    const lift = 0.1 * millimeter;
    const sk = newSketchOnPlane(context, id + "sketch", { "sketchPlane" : plane(vector(0 * meter, 0 * meter, topZ + lift), vector(0, 0, 1)) });
    for (var i = 0; i < size(labels); i += 1)
    {
        const t = labels[i];
        skText(sk, "t" ~ i, {
                    "text" : t[0],
                    "fontName" : "OpenSans-Regular.ttf",
                    "firstCorner" : at([t[1], t[2]], datumY),
                    "secondCorner" : at([t[3], t[4]], datumY) });
    }
    skSolve(sk);
    opExtrude(context, id + "extrude", {
                "entities" : qSketchRegion(id + "sketch"),
                "direction" : vector(0, 0, -1),
                "endBound" : BoundingType.BLIND,
                "endDepth" : J.deboss_depth + lift });
    opDeleteBodies(context, id + "delSketch", { "entities" : qCreatedBy(id + "sketch", EntityType.BODY) });
    return qCreatedBy(id + "extrude", EntityType.BODY);
}

// Optional L-shaped boot heel rest on the centreline: wall behind the heel datum, low step in front.
function heelRestBody(context is Context, id is Id, J is map, datumY is ValueWithUnits, topZ is ValueWithUnits) returns Query
{
    const halfW = J.heel_rest_width / 2;
    // YZ plane at x = -halfW: sketch x = world Y, sketch y = world Z
    const sk = newSketchOnPlane(context, id + "sketch", { "sketchPlane" : plane(vector(-halfW, 0 * meter, 0 * meter), vector(1, 0, 0), vector(0, 1, 0)) });
    const back = datumY - J.heel_rest_wall_length;
    const front = datumY + J.heel_rest_step_length;
    skPolyline(sk, "p", { "points" : [
                    vector(back, topZ), vector(back, topZ + J.heel_rest_wall_height), vector(datumY, topZ + J.heel_rest_wall_height),
                    vector(datumY, topZ + J.heel_rest_step_height), vector(front, topZ + J.heel_rest_step_height), vector(front, topZ),
                    vector(back, topZ)] });
    skSolve(sk);
    opExtrude(context, id + "extrude", {
                "entities" : qSketchRegion(id + "sketch"),
                "direction" : vector(1, 0, 0),
                "endBound" : BoundingType.BLIND,
                "endDepth" : J.heel_rest_width });
    opDeleteBodies(context, id + "delSketch", { "entities" : qCreatedBy(id + "sketch", EntityType.BODY) });
    return qCreatedBy(id + "extrude", EntityType.BODY);
}

// Flat plate bounding the holes + margin, with screw-clearance holes, chamfered on the bottom, rounded corners.
function buildFitPlate(context is Context, id is Id, J is map, holes is array, datumY is ValueWithUnits, name is string)
{
    const mm = millimeter;
    var pts = [];
    for (var p in holes)
        pts = append(pts, at(p, datumY));
    var xMax = 0 * mm;
    var yMin = pts[0][1];
    var yMax = pts[0][1];
    for (var p in pts)
    {
        xMax = max(xMax, abs(p[0]));
        yMin = min(yMin, p[1]);
        yMax = max(yMax, p[1]);
    }
    const margin = J.plate_margin;
    const sk = newSketchOnPlane(context, id + "sketch", { "sketchPlane" : plane(vector(0, 0, 0) * meter, vector(0, 0, 1)) });
    skRectangle(sk, "rect", { "firstCorner" : vector(-xMax - margin, yMin - margin), "secondCorner" : vector(xMax + margin, yMax + margin) });
    for (var i = 0; i < size(pts); i += 1)
        skCircle(sk, "h" ~ i, { "center" : pts[i], "radius" : J.plate_hole_diameter / 2 });
    skSolve(sk);
    opExtrude(context, id + "extrude", {
                "entities" : qSketchRegion(id + "sketch", true),
                "direction" : vector(0, 0, 1),
                "endBound" : BoundingType.BLIND,
                "endDepth" : J.plate_thickness });
    opDeleteBodies(context, id + "delSketch", { "entities" : qCreatedBy(id + "sketch", EntityType.BODY) });
    const body = qCreatedBy(id + "extrude", EntityType.BODY);
    const bottomFace = qCapEntity(id + "extrude", CapType.START, EntityType.FACE);
    const holeEdges = qGeometry(qAdjacent(bottomFace, AdjacencyType.EDGE, EntityType.EDGE), GeometryType.CIRCLE);
    opChamfer(context, id + "chamfer", { "entities" : holeEdges, "chamferType" : ChamferType.EQUAL_OFFSETS, "width" : J.plate_chamfer });
    const cornerEdges = qParallelEdges(qOwnedByBody(body, EntityType.EDGE), vector(0, 0, 1));
    opFillet(context, id + "fillet", { "entities" : qGeometry(cornerEdges, GeometryType.LINE), "radius" : margin });
    setProperty(context, { "entities" : body, "propertyType" : PropertyType.NAME, "value" : name });
}
