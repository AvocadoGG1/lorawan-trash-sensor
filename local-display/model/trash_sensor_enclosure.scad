// Photo-based enclosure concept, NOT a measured replica. All dimensions in mm.
// Open in OpenSCAD, adjust parameters, F6, then export the selected part.
// Example: openscad -o body_usb_c.stl -D 'part="body"' -D 'usb_style="usb_c"' trash_sensor_enclosure.scad

part = "layout"; // [layout,body,lid,assembled,exploded]
usb_style = "usb_c"; // [usb_c,micro_usb,none]

// ESTIMATED envelope. Measure the real enclosure before making a fitted part.
case_width = 80;
case_length = 86;
body_height = 32;
wall = 2.4;
floor_thickness = 2.4;
corner_radius = 4;
lid_thickness = 2.4;
lip_depth = 3;
lip_wall = 1.4;
fit_clearance = 0.30; // per side; calibrate to printer/material

// HC-SR04 face openings: estimated pitch and clearance, verify on actual sensor.
sensor_hole_diameter = 16.6;
sensor_center_spacing = 26;
sensor_y = -22;

// Ports on the LEFT wall (negative X). Positions are placeholders.
usb_y = 18;
usb_z = 12;
usb_c_width = 10;
usb_c_height = 4.6;
micro_usb_width = 8.5;
micro_usb_height = 3.8;
antenna_y = -4;
antenna_z = 12;
antenna_hole_diameter = 6.5;

// Revised screw closure, not a reconstruction of the original snap/slide latch.
boss_diameter = 7.2;
boss_inset = wall + boss_diameter/2 - 0.3;
screw_pilot_diameter = 2.6; // starting point for M3 plastic-thread screws
screw_clearance_diameter = 3.4;
head_recess_diameter = 6.4;
head_recess_depth = 1.0;

// ---- Display window and USER button access in the lid ----
// X/Y are CASE coordinates, seen looking at the closed lid from outside with
// the USB/antenna wall on the left: +X right, +Y up. lid() mirrors Y itself.
//
// PROVISIONAL POSITIONS: the case has no board mounts, so nothing fixes where
// the board sits. Defaults assume the display faces the lid, the Micro USB end
// is at the left wall, and the board is centred on the USB aperture. A separate
// USB-C breakout would push the board away from the wall and move both openings.
board_usb_end_x = -case_width/2 + wall + 1; // ASSUMED board placement
board_center_y = usb_y;                    // ASSUMED board placement
board_width = 22.86;             // Heltec AB02.pdf section 4.1 drawing
// ESTIMATES, scaled from Heltec's drawing/pinout photo; not dimensioned there.
oled_center_from_usb_end = 34.0; // centre of the visible glass, along the board
user_button_from_usb_end = 6.5;  // about 6.0 to 7.2 depending on Heltec source
user_button_protrusion = 1.2;    // plunger beyond the board's long edge

window_enabled = true;
// Heltec gives only "0.96-inch" 128x64, i.e. about 21.8 x 10.9 mm lit area if
// pixels are square. The opening is deliberately oversized (estimated).
window_width = 28;    // X, along the board
window_height = 16;   // Y
window_x = board_usb_end_x + oled_center_from_usb_end; // PROVISIONAL
window_y = board_center_y;                            // PROVISIONAL
window_corner_radius = 1.5;
// Pane drops in from the INSIDE onto a ledge. Cut it to pane_width x
// pane_height. The ledge stops it falling OUT; only adhesive resists a push IN.
pane_thickness = 2.0;
pane_clearance = 0.30;        // per side; calibrate to printer/material
pane_ledge = 2.5;             // pane overlap on the ledge, per side
window_face_thickness = 1.2;  // lid material left in front of the pane
pane_glue_gap = 0.2;          // adhesive film between ledge and pane
pane_rim_extra = 1.0;         // rim above pane back, to key an adhesive fillet
pane_rim_wall = 1.6;

// The USER switch is SIDE-actuated: its plunger points out of the board's long
// edge, not at the lid. This slot therefore sits just outside the plunger. Put
// a thin NON-METALLIC tool down the slot and tilt its handle away from the
// board, so the tip swings inwards and presses the plunger.
button_access_enabled = true;
button_slot_width = 3.0;      // X; tool diameter plus play
button_slot_length = 5.5;     // Y; room to tilt the tool
button_access_x = board_usb_end_x + user_button_from_usb_end; // PROVISIONAL
button_access_y = board_center_y + board_width/2 + user_button_protrusion + 0.9; // PROVISIONAL

min_lid_web = 1.2; // least lid material between any two features

$fn = 72;
eps = 0.05;

assert(case_width > 2*boss_inset + sensor_hole_diameter);
assert(case_length > 2*boss_inset + 20);
assert(body_height > floor_thickness + lip_depth + 5);
assert(usb_z > floor_thickness + usb_c_height/2);
assert(corner_radius > wall);

pane_width = window_width + 2*pane_ledge;
pane_height = window_height + 2*pane_ledge;
pocket_width = pane_width + 2*pane_clearance;
pocket_height = pane_height + 2*pane_clearance;
rim_width = pocket_width + 2*pane_rim_wall;
rim_height = pocket_height + 2*pane_rim_wall;
rim_top = window_face_thickness + pane_glue_gap + pane_thickness + pane_rim_extra;
// Space inside the locating lip, and keep-out radius around each screw: the
// head recess plus a web, or the lip's clearance for the body post.
lip_inner_x = case_width/2 - wall - fit_clearance - lip_wall;
lip_inner_y = case_length/2 - wall - fit_clearance - lip_wall;
screw_keepout = max(head_recess_diameter/2 + min_lid_web, (boss_diameter+1)/2);
screw_x = case_width/2 - boss_inset;
screw_y = case_length/2 - boss_inset;

// Distance from a point to an axis-aligned w x h rectangle centred on cx,cy.
function rect_gap(px,py,cx,cy,w,h) =
    norm([max(abs(px-cx)-w/2,0), max(abs(py-cy)-h/2,0)]);
function screw_gap(cx,cy,w,h) =
    min([for (sx=[-screw_x,screw_x], sy=[-screw_y,screw_y])
        rect_gap(sx,sy,cx,cy,w,h)]);

if (window_enabled) {
    assert(window_width > 2*window_corner_radius && window_height > 2*window_corner_radius
           && window_corner_radius > 0, "Window too small for its corner radius");
    assert(pane_thickness > 0 && pane_clearance >= 0 && pane_glue_gap >= 0
           && pane_rim_extra >= 0, "Invalid pane dimensions");
    assert(pane_ledge >= 1.5, "Pane ledge too narrow to glue");
    assert(pane_rim_wall >= 1.2, "Pane rim too thin");
    assert(window_face_thickness >= 0.8 && window_face_thickness < lid_thickness,
           "Window face must be at least 0.8 mm and thinner than the lid");
    assert(rim_top > lid_thickness, "Pane rim must rise above the lid inner face");
    assert(rim_top <= lid_thickness + lip_depth, "Pane rim is deeper than the locating lip");
    assert(abs(window_x) + rim_width/2 + fit_clearance <= lip_inner_x,
           "Window or pane rim hits the lip/edge in X");
    assert(abs(window_y) + rim_height/2 + fit_clearance <= lip_inner_y,
           "Window or pane rim hits the lip/edge in Y");
    assert(screw_gap(window_x,window_y,rim_width,rim_height) >= screw_keepout,
           "Window or pane rim hits a screw hole or post");
}
if (button_access_enabled) {
    assert(button_slot_width > 0 && button_slot_length >= button_slot_width,
           "Button slot must be at least as long as it is wide");
    assert(abs(button_access_x) + button_slot_width/2 + min_lid_web <= lip_inner_x,
           "Button slot hits the lip/edge in X");
    assert(abs(button_access_y) + button_slot_length/2 + min_lid_web <= lip_inner_y,
           "Button slot hits the lip/edge in Y");
    // Round-ended slot = its centre line grown by half the slot width.
    assert(screw_gap(button_access_x,button_access_y,0,button_slot_length-button_slot_width)
           - button_slot_width/2 >= screw_keepout, "Button slot hits a screw hole or post");
    assert(!window_enabled ||
           abs(button_access_x-window_x) >= (button_slot_width+rim_width)/2 + min_lid_web ||
           abs(button_access_y-window_y) >= (button_slot_length+rim_height)/2 + min_lid_web,
           "Button slot hits the window or pane rim");
}

module rounded_rect(w, l, r) {
    hull() for (x=[-w/2+r,w/2-r], y=[-l/2+r,l/2-r])
        translate([x,y]) circle(r=r);
}

module rounded_prism(w,l,h,r) {
    linear_extrude(height=h) rounded_rect(w,l,r);
}

module screw_positions() {
    for (x=[-case_width/2+boss_inset,case_width/2-boss_inset],
         y=[-case_length/2+boss_inset,case_length/2-boss_inset])
        translate([x,y,0]) children();
}

module port_cutout(w,h) {
    // Local XY of extrusion becomes YZ of the enclosure.
    translate([-case_width/2-eps,usb_y,usb_z]) rotate([90,0,90])
        linear_extrude(height=wall+2*eps)
            rounded_rect(w,h,h/2-0.01);
}

module body() {
    difference() {
        union() {
            difference() {
                rounded_prism(case_width,case_length,body_height,corner_radius);
                translate([0,0,floor_thickness])
                    rounded_prism(case_width-2*wall,case_length-2*wall,
                                  body_height,corner_radius-wall);
            }
            screw_positions() cylinder(d=boss_diameter,h=body_height);
        }
        for (x=[-sensor_center_spacing/2,sensor_center_spacing/2])
            translate([x,sensor_y,-eps])
                cylinder(d=sensor_hole_diameter,h=floor_thickness+2*eps);
        translate([-case_width/2-eps,antenna_y,antenna_z]) rotate([0,90,0])
            cylinder(d=antenna_hole_diameter,h=wall+2*eps);
        if (usb_style=="usb_c") port_cutout(usb_c_width,usb_c_height);
        if (usb_style=="micro_usb") port_cutout(micro_usb_width,micro_usb_height);
        screw_positions() translate([0,0,floor_thickness])
            cylinder(d=screw_pilot_diameter,h=body_height);
    }
}

// Case X/Y to lid print orientation: the lid is turned over about X to fit.
module on_lid(x,y) {
    translate([x,-y,0]) children();
}

module lid() {
    // Print orientation: outside face on bed; locating lip points upward.
    iw = case_width - 2*(wall+fit_clearance);
    il = case_length - 2*(wall+fit_clearance);
    ir = max(0.5,corner_radius-wall-fit_clearance);
    difference() {
        union() {
            rounded_prism(case_width,case_length,lid_thickness,corner_radius);
            translate([0,0,lid_thickness-eps]) difference() {
                rounded_prism(iw,il,lip_depth+eps,ir);
                translate([0,0,-eps])
                    rounded_prism(iw-2*lip_wall,il-2*lip_wall,
                                  lip_depth+3*eps,max(0.2,ir-lip_wall));
                screw_positions() translate([0,0,-eps])
                    cylinder(d=boss_diameter+1,h=lip_depth+3*eps);
            }
            if (window_enabled) on_lid(window_x,window_y)
                rounded_prism(rim_width,rim_height,rim_top,pane_rim_wall+0.5);
        }
        screw_positions() translate([0,0,-eps])
            cylinder(d=screw_clearance_diameter,h=lid_thickness+lip_depth+2*eps);
        screw_positions() translate([0,0,-eps])
            cylinder(d=head_recess_diameter,h=head_recess_depth+eps);
        if (window_enabled) on_lid(window_x,window_y) {
            translate([0,0,-eps])
                rounded_prism(window_width,window_height,rim_top+2*eps,window_corner_radius);
            // Nearly square corners so a plain rectangular pane fits.
            translate([0,0,window_face_thickness])
                rounded_prism(pocket_width,pocket_height,rim_top,0.5);
        }
        if (button_access_enabled) on_lid(button_access_x,button_access_y)
            translate([0,0,-eps]) linear_extrude(height=lid_thickness+2*eps) hull()
                for (y=[-1,1]) translate([0,y*(button_slot_length-button_slot_width)/2])
                    circle(d=button_slot_width);
    }
}

if (part=="body") body();
else if (part=="lid") {
    if (window_enabled) echo(str("Cut clear pane to ",pane_width," x ",pane_height,
                                 " x ",pane_thickness," mm"));
    lid();
}
else if (part=="layout") {
    color("CadetBlue") body();
    translate([case_width+12,0,0]) color("LightSeaGreen") lid();
}
else if (part=="assembled" || part=="exploded") {
    color("CadetBlue") body();
    translate([0,0,body_height+lid_thickness+(part=="exploded" ? 24 : 0)])
        rotate([180,0,0]) color("LightSeaGreen") lid();
}
else assert(false,"Unknown part selector");
