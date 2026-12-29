// Scenes for the overview pictures. Uses the exported enclosure STL files and
// the coloured board model (board/board_model.scad). Numbers mirror
// enclosure/v3/trash_sensor_v3.scad.
include <board/board_model.scad>

scene = "finished";     // finished | exploded | case
only = "all";           // case scene: all | box | lid | mount
E = "../../../enclosure/v3/";   // the exported case meshes

out_x = 105.2;  out_y = 103.2;  box_h = 27;  lid_t = 3.6;  floor_t = 3;
plate_z = 38.6; plate_t = 4;   plate_x0 = -8;
pcb_x = 6.6;    pcb_y = 6.6;   pcb_z = 8;
bat_x = 6.6;    bat_y = 58.8;
probe_x = 117.4; probe_y = 36;
gland_y = 78;   gland_z = 14;
leg_y0 = 113.2; leg_y1 = 118.2;  mount_mid = 69.6;
sma = [12.6, 19.6];
boss_xy = [[22.6, 23.6], [22.6, 79.6], [82.6, 23.6], [82.6, 79.6]];
lobes = [[-0.8, -0.8], [106, -0.8], [-0.8, 104], [106, 104]];
clamp_z = [20.6, -2.4];   // hose clamp slot centres in the pole mount
board_holes = [[10.1, 43.1], [10.1, 10.1], [53.6, 43.1], [42.6, 10.1]];
pole_r = 38;
pole_c = [mount_mid, leg_y1 + 1 + pole_r / sin(60)];

c_case = [0.87, 0.86, 0.83];
c_mount = [0.80, 0.79, 0.76];
c_dark = [0.13, 0.13, 0.14];
c_steel = [0.72, 0.73, 0.75];
c_gold = [0.80, 0.66, 0.30];
$fn = 48;

module box_p()   { import(str(E, "box.stl")); }
module lid_p()   { import(str(E, "lid.stl")); }
module mount_p() { rotate([0, 90, 0]) translate([0, 0, plate_x0]) import(str(E, "mount_pole.stl")); }

module board()   { translate([pcb_x + 33, pcb_y + 20, pcb_z + 0.8]) board_model(); }

module battery() {
  color([0.17, 0.36, 0.62]) translate([bat_x + 2, bat_y, floor_t]) hull()
    for (dy = [9.25, 27.75]) translate([0, dy, 9]) rotate([0, 90, 0]) cylinder(d = 18, h = 65);
  color([0.85, 0.75, 0.2]) translate([bat_x + 66, bat_y + 4, floor_t + 3]) cube([1.6, 29, 12]);
}

module screw(len, head = 5.6) color(c_steel) {
  cylinder(d = head, h = 2.2);
  translate([0, 0, -len]) cylinder(d = 2.9, h = len);
}

module probe() color(c_dark) translate([probe_x, probe_y, 0]) {
  translate([0, 0, -14]) cylinder(d = 28, h = 12);
  translate([0, 0, -14]) cylinder(d = 22, h = 40);
  translate([0, 0, -14.4]) color([0.3, 0.3, 0.32]) cylinder(d = 21, h = 1);
}

module cable(pts, d = 4) color(c_dark)
  for (i = [0 : len(pts) - 2]) hull() { translate(pts[i]) sphere(d = d); translate(pts[i + 1]) sphere(d = d); }

module probe_cable() cable([[probe_x, probe_y, 26], [probe_x, probe_y, 31], [probe_x + 4, probe_y + 10, 33.5],
                            [probe_x + 12, probe_y + 24, 31], [probe_x + 13, gland_y - 3, 22],
                            [probe_x + 11, gland_y, gland_z], [out_x + 20, gland_y, gland_z]]);

module gland() color([0.27, 0.27, 0.29]) translate([out_x, gland_y, gland_z]) rotate([0, 90, 0]) {
  cylinder(d = 17.5, h = 5, $fn = 6);
  translate([0, 0, 5]) cylinder(d = 12, h = 4);
  translate([0, 0, 9]) cylinder(d1 = 16, d2 = 14, h = 11, $fn = 6);
  translate([0, 0, 20]) cylinder(d1 = 11, d2 = 8, h = 3);
}

module sma_hardware() translate([sma[0], sma[1], 0]) {
  color(c_dark) translate([0, 0, -1.1]) cylinder(d = 9, h = 1.1);          // O-ring
  color(c_steel) translate([0, 0, -2.1]) cylinder(d = 12, h = 1);           // washer
  color(c_gold) translate([0, 0, -4.6]) cylinder(d = 9.2, h = 2.4, $fn = 6); // nut
}

module antenna() color(c_dark) translate([sma[0], sma[1], -5]) {
  translate([0, 0, -9]) cylinder(d = 9.5, h = 9, $fn = 24);
  translate([0, 0, -20]) cylinder(d1 = 10.5, d2 = 9.5, h = 11);
  translate([0, 0, -34]) cylinder(d = 10.5, h = 14);
  translate([0, 0, -147]) cylinder(d1 = 6.5, d2 = 8.2, h = 113);
  translate([0, 0, -147]) sphere(d = 6.5);
}

module pole() color([0.63, 0.65, 0.67]) translate([pole_c[0], pole_c[1], -172]) cylinder(r = pole_r, h = 262, $fn = 96);

module hose_clamp(zc) color([0.58, 0.59, 0.61]) {
  r = pole_r + 0.5;
  for (side = [1, -1]) {
    s = [mount_mid + side * 44.05, leg_y0 - 0.6];
    d = norm(s - pole_c);
    a = atan2(s[1] - pole_c[1], side * (s[0] - pole_c[0])) + acos(r / d);
    t = pole_c + r * [side * cos(a), sin(a)];
    hull() {
      translate([s[0] - 0.4, s[1], zc - 6.3]) cube([0.8, 0.8, 12.6]);
      translate([t[0] - 0.4, t[1], zc - 6.3]) cube([0.8, 0.8, 12.6]);
    }
  }
  s = [mount_mid + 44.05, leg_y0 - 0.6];
  a = atan2(s[1] - pole_c[1], s[0] - pole_c[0]) + acos(r / norm(s - pole_c));
  translate([pole_c[0], pole_c[1], zc - 6.3]) rotate([0, 0, a]) rotate_extrude(angle = 180 - 2 * a, $fn = 96)
    translate([r, 0]) square([0.8, 12.6]);
  translate([pole_c[0] + (r + 0.8) * cos(40), pole_c[1] + (r + 0.8) * sin(40), zc - 6.5]) rotate([0, 0, 40 + 90])
    translate([-8, -7, 0]) cube([16, 7, 13]);
  translate([mount_mid - 44.05, leg_y0 - 1.2, zc - 6.3]) cube([88.1, 0.8, 12.6]);
}

if (scene == "finished") {
  color(c_case) box_p();
  color(c_case) translate([0, 0, box_h]) lid_p();
  color(c_mount) mount_p();
  for (b = boss_xy) translate([b[0], b[1], plate_z + plate_t]) screw(8);
  probe(); probe_cable(); gland(); sma_hardware(); antenna();
  pole(); for (z = clamp_z) hose_clamp(z);
}
else if (scene == "exploded") {
  up_board = 34;  up_lid = 62;  up_mount = 104;
  color(c_case) box_p();
  translate([0, 0, up_board]) { board(); battery(); }
  for (h = board_holes) translate([h[0], h[1], pcb_z + 1.6 + up_board + 16]) screw(6);
  color(c_case) translate([0, 0, box_h + up_lid]) lid_p();
  for (l = lobes) translate([l[0], l[1], box_h + lid_t + up_lid + 16]) screw(16);
  color(c_mount) translate([0, 0, up_mount]) mount_p();
  for (b = boss_xy) translate([b[0], b[1], plate_z + plate_t + up_mount + 16]) screw(10);
  translate([26, 0, 0]) gland();
  translate([0, 0, -30]) probe();
  translate([0, 0, -12]) sma_hardware();
  translate([0, 0, -18]) antenna();
}
else if (scene == "case") {   // the printed parts alone, for the line drawing
  if (only == "all" || only == "box") color("white") box_p();
  if (only == "all" || only == "lid") color("white") translate([0, 0, box_h + 50]) lid_p();
  if (only == "all" || only == "mount") color("white") translate([0, 0, 96]) mount_p();
}
