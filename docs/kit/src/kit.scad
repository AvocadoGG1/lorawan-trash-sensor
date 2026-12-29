// Kit prototype in the v3 enclosure: the AB02S and the 2000 mAh LiPo inside
// the printed box, the HC-SR04 in its holder under the probe clamp. Box, lid
// and mount are the same exported meshes as the Rev A pictures; numbers mirror
// enclosure/v3/trash_sensor_v3.scad and docs/overview/src/viz.scad.
//
// Scenes: finished (on the pole) | exploded | inside (box from above, no lid)
//   openscad -D "scene=\"exploded\"" --colorscheme=Metallic --imgsize=2000,2400 --camera=0,0,0,66,0,38,500 --autocenter --viewall --projection=p -o exp_raw.png kit.scad
use <../../../enclosure/v3/hcsr04_holder.scad>

scene = "finished";
E = "../../../enclosure/v3/";

out_x = 105.2;  out_y = 103.2;  box_h = 27;  lid_t = 3.6;  floor_t = 3;
plate_z = 38.6; plate_t = 4;   plate_x0 = -8;
probe_x = 117.4; probe_y = 36;
gland_y = 78;   gland_z = 14;
leg_y1 = 118.2; leg_y0 = 113.2; mount_mid = 69.6;
sma = [12.6, 19.6];
boss_xy = [[22.6, 23.6], [22.6, 79.6], [82.6, 23.6], [82.6, 79.6]];
lobes = [[-0.8, -0.8], [106, -0.8], [-0.8, 104], [106, 104]];
clamp_z = [20.6, -2.4];   // hose clamp slot centres in the pole mount
pole_r = 38;
pole_c = [mount_mid, leg_y1 + 1 + pole_r / sin(60)];

// Kit parts. Sizes not measured: AB02S taken as 52 x 26 mm, the LiPo as
// 60 x 35 x 9 mm.
ab_x = 14.4;  ab_y = 13.4;  ab_l = 52;  ab_w = 26;
pin_len = 8.5;                         // header pins below the board
ab_z = floor_t + pin_len;              // board underside, on a foam pad
bat = [10.4, 58.4, floor_t];  bat_s = [60, 35, 9];

c_case = [0.87, 0.86, 0.83];
c_mount = [0.80, 0.79, 0.76];
c_dark = [0.13, 0.13, 0.14];
c_steel = [0.72, 0.73, 0.75];
c_gold = [0.80, 0.66, 0.30];
$fn = 48;

module box_p()   { import(str(E, "box.stl")); }
module lid_p()   { import(str(E, "lid.stl")); }
module mount_p() { rotate([0, 90, 0]) translate([0, 0, plate_x0]) import(str(E, "mount_pole.stl")); }

module ab02s() {
  color([0.09, 0.09, 0.10]) cube([ab_l, ab_w, 1.6]);
  // screen in its clear frame
  color([0.85, 0.86, 0.87]) translate([9, 3, 1.6]) cube([30, 20, 3.2]);
  color([0.05, 0.06, 0.08]) translate([12, 5, 4.8]) cube([25, 15, 0.4]);
  color(c_steel) translate([ab_l - 7, ab_w/2 - 4, 1.6]) cube([7.5, 8, 3]);            // USB
  color([0.9, 0.9, 0.9]) translate([ab_l - 13, 3, 1.6]) cube([3, 3, 1.5]);           // button
  color(c_gold) translate([2, 4, 1.6]) cube([3, 3, 1.2]);                           // u.FL
  // header rows, pins down
  for (y = [1.3, ab_w - 1.3]) {
    color(c_dark) translate([3, y - 1.25, -2.5]) cube([ab_l - 6, 2.5, 2.5]);
    for (i = [0 : 17]) color(c_gold) translate([4.3 + i*2.54, y, -pin_len]) cylinder(d = 0.64, h = pin_len, $fn = 8);
  }
}

module foam() color([0.33, 0.36, 0.40]) translate([ab_x + 6, ab_y + 4, floor_t]) cube([ab_l - 12, ab_w - 8, pin_len]);

module lipo() {
  color([0.93, 0.78, 0.24]) translate(bat) cube(bat_s);
  color([0.97, 0.96, 0.92]) translate(bat + [6, 5, bat_s[2]]) cube([40, 25, 0.2]);
}

module wire(pts, c, d = 1.6) color(c)
  for (i = [0 : len(pts) - 2]) hull() { translate(pts[i]) sphere(d = d, $fn = 12); translate(pts[i + 1]) sphere(d = d, $fn = 12); }

module inside_wires() {
  // battery lead to the JST on the AB02S
  wire([[bat[0] + bat_s[0], bat[1] + 10, 8], [bat[0] + bat_s[0] + 2, bat[1] + 4, 12], [ab_x + ab_l - 2, ab_y + ab_w - 4, ab_z + 2]], [0.75, 0.15, 0.12], 1.4);
  wire([[bat[0] + bat_s[0], bat[1] + 14, 8], [bat[0] + bat_s[0] + 4, bat[1] + 6, 11], [ab_x + ab_l - 2, ab_y + ab_w - 6, ab_z + 2]], c_dark, 1.4);
  // sensor wires from the header to the gland
  cols = [[0.76, 0.25, 0.18], c_dark, [0.18, 0.44, 0.69], [0.11, 0.54, 0.36]];
  for (i = [0 : 3]) wire([[ab_x + 30 + i*2.54, ab_y + ab_w - 1.3, ab_z - 3],
                         [ab_x + 40 + i*2, ab_y + ab_w + 6, ab_z - 4], [out_x - 14.4, gland_y - 3 + i*2, gland_z - 2],
                         [out_x - 3, gland_y, gland_z]], cols[i], 1.3);
  // u.FL lead to the SMA bulkhead in the floor
  wire([[ab_x + 3.5, ab_y + 5.5, ab_z + 3], [ab_x - 1, ab_y + 4, ab_z + 6], [sma[0], sma[1], 9], [sma[0], sma[1], 5]], c_dark, 1.2);
}

module sma_bulkhead() translate([sma[0], sma[1], 0]) {
  color(c_gold) translate([0, 0, 3]) cylinder(d = 8, h = 3, $fn = 6);                 // inner nut
  color(c_gold) translate([0, 0, -5]) cylinder(d = 6.3, h = 11);                     // body
  color(c_gold) translate([0, 0, -2.4]) cylinder(d = 9.2, h = 2.4, $fn = 6);         // outer nut
}

module stub_antenna() color(c_dark) translate([sma[0], sma[1], -5]) {
  translate([0, 0, -8]) color(c_gold) cylinder(d = 8, h = 8, $fn = 6);
  translate([0, 0, -58]) cylinder(d = 10, h = 50);
  translate([0, 0, -58]) sphere(d = 10);
}

module hcsr04() {          // face down, origin at the centre of the front face
  color([0.14, 0.31, 0.58]) cube([20, 45, 1.6], center = false, $fn = 8);
}

module sensor() {          // HC-SR04 in its holder; z = 0 is the box underside
  f = -hcsr04_face_below_clamp();
  color(c_mount) translate([probe_x, probe_y, f]) hcsr04_holder();
  translate([probe_x, probe_y, f]) {
    color([0.14, 0.31, 0.58]) translate([-10, -22.5, 0]) cube([20, 45, 1.6]);
    for (s = [-1, 1]) translate([0, s*13, 0]) {
      color([0.80, 0.81, 0.82]) translate([0, 0, -12]) difference() { cylinder(d = 16, h = 12); translate([0, 0, -1]) cylinder(d = 13.5, h = 12); }
      color([0.20, 0.20, 0.21]) translate([0, 0, -11.6]) cylinder(d = 13.6, h = 11.6);
    }
    color(c_steel) translate([-2, -5, -3.5]) cube([4, 10, 3.5]);                    // crystal
    for (i = [0 : 3]) color(c_gold) translate([10, -3.81 + i*2.54, 0.8]) rotate([0, 90, 0]) cylinder(d = 0.64, h = 8, $fn = 8);
    color(c_dark) translate([10, -5.2, -0.5]) cube([2.5, 10.4, 2.6]);
  }
}

module sensor_cable() let(f = -hcsr04_face_below_clamp())
  color(c_dark) for (p = [[[probe_x + 18, probe_y, f + 1], [probe_x + 22, probe_y + 6, f + 4]],
                          [[probe_x + 22, probe_y + 6, f + 4], [probe_x + 22, probe_y + 24, 4]],
                          [[probe_x + 22, probe_y + 24, 4], [probe_x + 12, gland_y, gland_z]],
                          [[probe_x + 12, gland_y, gland_z], [out_x + 20, gland_y, gland_z]]])
    hull() { translate(p[0]) sphere(d = 4.5); translate(p[1]) sphere(d = 4.5); }

module dupont() let(f = -hcsr04_face_below_clamp())
  color(c_dark) translate([probe_x + 17.5, probe_y - 5.5, f - 0.8]) cube([8, 11, 3.2]);

module gland() color([0.27, 0.27, 0.29]) translate([out_x, gland_y, gland_z]) rotate([0, 90, 0]) {
  cylinder(d = 17.5, h = 5, $fn = 6);
  translate([0, 0, 5]) cylinder(d = 12, h = 4);
  translate([0, 0, 9]) cylinder(d1 = 16, d2 = 14, h = 11, $fn = 6);
  translate([0, 0, 20]) cylinder(d1 = 11, d2 = 8, h = 3);
}

module screw(len, head = 5.6) color(c_steel) {
  cylinder(d = head, h = 2.2);
  translate([0, 0, -len]) cylinder(d = 2.9, h = len);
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
  translate([mount_mid - 44.05, leg_y0 - 1.2, zc - 6.3]) cube([88.1, 0.8, 12.6]);
}

module guts() {
  translate([ab_x, ab_y, ab_z]) ab02s();
  foam(); lipo(); inside_wires();
}

if (scene == "finished") {
  color(c_case) box_p();
  color(c_case) translate([0, 0, box_h]) lid_p();
  color(c_mount) mount_p();
  for (b = boss_xy) translate([b[0], b[1], plate_z + plate_t]) screw(8);
  sensor(); dupont(); sensor_cable(); gland(); sma_bulkhead(); stub_antenna();
  pole(); for (z = clamp_z) hose_clamp(z);
}
else if (scene == "exploded") {
  up_guts = 34;  up_lid = 66;  up_mount = 108;
  color(c_case) box_p();
  translate([0, 0, up_guts]) guts();
  color(c_case) translate([0, 0, box_h + up_lid]) lid_p();
  for (l = lobes) translate([l[0], l[1], box_h + lid_t + up_lid + 16]) screw(16);
  color(c_mount) translate([0, 0, up_mount]) mount_p();
  for (b = boss_xy) translate([b[0], b[1], plate_z + plate_t + up_mount + 16]) screw(10);
  translate([26, 0, 0]) gland();
  translate([0, 0, -26]) { sensor(); dupont(); }
  translate([0, 0, -14]) { sma_bulkhead(); stub_antenna(); }
}
else if (scene == "inside") {
  color(c_case) box_p();
  guts(); sma_bulkhead(); gland();
  sensor(); dupont();
}
