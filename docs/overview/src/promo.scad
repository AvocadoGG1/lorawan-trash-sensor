// Promo video scenes. One frame per run:
//   openscad -D shot=N -D u=0..1 --camera=0,0,0,0,0,0,900 --projection=p -o f.png promo.scad
// The camera is fixed looking down the z axis; cam() turns and moves the scene instead.
include <viz.scad>
scene = "none";
E = "stl/";   // binary copies of the case meshes (render_frames.py binstl)
shot = 1;
u = 0;          // 0..1 within the shot

D0 = 900;
function ss(x) = x <= 0 ? 0 : x >= 1 ? 1 : x * x * (3 - 2 * x);
function win(a, b) = ss((u - a) / (b - a));
function mix(a, b, k) = a + (b - a) * k;
function frac(x) = x - floor(x);

module cam(rx, rz, dist, target, shift = [0, 0])
  translate([shift[0], shift[1], D0 - dist]) rotate([-rx, 0, 0]) rotate([0, 0, -rz]) translate(-target) children();

// e = explode amount 0..1 for: board, board screws, SMA hardware, antenna, probe, lid, lid screws, mount, mount screws
module unit(e = [0, 0, 0, 0, 0, 0, 0, 0, 0]) {
  color(c_case) box_p();
  translate([0, 0, 34 * e[0]]) { board(); battery(); }
  for (h = board_holes) translate([h[0], h[1], pcb_z + 1.6 + 34 * e[0] + 22 * e[1]]) screw(6);
  color(c_case) translate([0, 0, box_h + 62 * e[5]]) lid_p();
  for (l = lobes) translate([l[0], l[1], box_h + lid_t + 62 * e[5] + 22 * e[6]]) screw(16);
  color(c_mount) translate([0, 0, 104 * e[7]]) mount_p();
  for (b = boss_xy) translate([b[0], b[1], plate_z + plate_t + 104 * e[7] + 22 * e[8]]) screw(8);
  translate([26 * e[4], 0, 0]) gland();
  translate([0, 0, -30 * e[4]]) probe();
  if (e[4] == 0) probe_cable();
  translate([0, 0, -14 * e[2]]) sma_hardware();
  translate([0, 0, -14 * e[2] - 16 * e[3]]) antenna();
}

// ---- shot 4: the sensor at work above a bin -------------------------------
G = -2450;                         // ground, below the box floor
bin_top = G + 1200;
bin_x0 = probe_x - 1150;  bin_x1 = probe_x + 650;
bin_y1 = 96;  bin_y0 = bin_y1 - 950;  bin_yb0 = bin_y1 - 760;   // top front edge, bottom front edge
bin_wall = 28;
fill = mix(0.30, 0.85, win(0.45, 0.92));
trash_top = G + 60 + fill * (bin_top - G - 60);

module bin_solid(inset, z0, z1) hull() {
  translate([bin_x0 + inset, bin_yb0 + inset, z0]) cube([bin_x1 - bin_x0 - 2 * inset, bin_y1 - bin_yb0 - 2 * inset, 1]);
  translate([bin_x0 + inset, bin_y0 + inset, z1 - 1]) cube([bin_x1 - bin_x0 - 2 * inset, bin_y1 - bin_y0 - 2 * inset, 1]);
}

module bin() {
  color([0.12, 0.34, 0.26]) difference() {
    bin_solid(0, G, bin_top);
    bin_solid(bin_wall, G + 60, bin_top + 60);
  }
  color([0.17, 0.43, 0.33]) difference() {      // rim
    translate([bin_x0 - 18, bin_y0 - 18, bin_top - 45]) cube([bin_x1 - bin_x0 + 36, bin_y1 - bin_y0 + 36, 45]);
    translate([bin_x0 + bin_wall, bin_y0 + bin_wall, bin_top - 60]) cube([bin_x1 - bin_x0 - 2 * bin_wall, bin_y1 - bin_y0 - 2 * bin_wall, 90]);
  }
  color([0.10, 0.28, 0.21]) for (x = [bin_x0 - 80, bin_x1]) translate([x, bin_y0 + 220, G + 620]) cube([80, 560, 150]);
}

bag_cols = [[0.09, 0.09, 0.1], [0.2, 0.2, 0.22], [0.82, 0.82, 0.8], [0.09, 0.09, 0.1], [0.16, 0.3, 0.5]];
module trash() {
  color([0.15, 0.15, 0.17]) intersection() {
    bin_solid(bin_wall + 2, G + 60, bin_top + 60);
    translate([bin_x0, bin_y0 - 100, G]) cube([bin_x1 - bin_x0, 1300, trash_top - G - 50]);
  }
  for (i = [0 : 14]) {
    r = floor(i / 5);
    c = i % 5;
    translate([bin_x0 + 190 + c * 355 + 40 * sin(i * 97), bin_y1 - 150 - r * 232 + 30 * cos(i * 53), trash_top - 45 + 22 * sin(i * 41)])
      color(bag_cols[(i * 3 + r) % 5]) scale([1, 0.86, 0.55]) sphere(r = 160 + 18 * cos(i * 71), $fn = 28);
  }
}

module pulses(tube) {
  ptop = -18;
  pbot = trash_top + 70;
  for (k = [0 : 2]) {
    p = frac(u * 7 + k / 3);
    down = p < 0.5;
    s = down ? p / 0.5 : (p - 0.5) / 0.5;
    z = down ? mix(ptop, pbot, s) : mix(pbot, ptop, s);
    r = 24 + (ptop - z) * 0.085;
    color(down ? [1.0, 0.78, 0.12] : [0.35, 0.85, 1.0]) translate([probe_x, probe_y, z])
      rotate_extrude($fn = 48) translate([r, 0]) circle(r = down ? tube : tube * 0.7, $fn = 12);
  }
}

module site() {
  unit();
  color([0.63, 0.65, 0.67]) translate([pole_c[0], pole_c[1], G]) cylinder(r = pole_r, h = 1900 - G, $fn = 64);
  hose_clamp(20);
  hose_clamp(-3);
  color([0.25, 0.26, 0.28]) translate([-100, -350, G - 20]) cylinder(r = 2500, h = 20, $fn = 96);
  bin();
  trash();
}

if (shot == 1) {
  cam(mix(84, 76, ss(u)), mix(12, 52, u), mix(700, 600, ss(u)), [62, 46, -42], [105, 0]) unit();
}
else if (shot == 2) {
  k = win(0, 0.6);
  e = [win(0.50, 0.70), win(0.46, 0.60), win(0.50, 0.66), win(0.54, 0.74), win(0.34, 0.58),
       win(0.30, 0.52), win(0.24, 0.42), win(0.10, 0.36), win(0.04, 0.22)];
  cam(mix(76, 67, k), mix(52, 26, ss(u)), mix(600, 760, k), mix([62, 46, -42], [62, 46, 34], k),
      [mix(105, -170, win(0, 0.45)), 0]) unit(e);
}
else if (shot == 3) {
  cam(mix(54, 42, ss(u)), mix(-28, 18, u), mix(250, 200, ss(u)), [37.2, 24.2, 11], [34, 0]) board();
}
else if (shot == 4) {
  k = win(0.02, 0.50);
  cam(mix(99, 76, k), mix(30, 36, k) + 5 * u, mix(700, 7400, k), mix([70, 60, -40], [-150, -320, -1280], k),
      [mix(0, 820, k), mix(0, -60, k)]) {
    site();
    if (u > 0.06) pulses(mix(2.5, 11, k));
  }
}
else {
  cam(78, mix(38, 70, u), 640, [62, 46, -42], [-150, 0]) unit();
}
