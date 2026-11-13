// Assembly animation: the exploded parts come together, the unit goes onto a
// pole, and the camera drops to the view from below. Render with a fixed
// camera looking down the z axis; the scene is turned instead:
//   openscad --animate N --camera=0,0,0,0,0,0,900 --projection=p -o f.png anim.scad
// t0 and tspan let several processes share the frames.
include <viz.scad>
scene = "none";
E = "stl/";   // binary copies of the case meshes (render_frames.py binstl)
t0 = 0;
tspan = 1;
t = t0 + $t * tspan;

D0 = 900;
function ss(x) = x <= 0 ? 0 : x >= 1 ? 1 : x * x * (3 - 2 * x);
function win(a, b) = ss((t - a) / (b - a));      // 0 before a, 1 after b
function ex(a, b) = 1 - win(a, b);               // explode factor of a part
function mix(a, b, k) = a + (b - a) * k;

// camera path
k_tilt = win(0.60, 0.74);                         // above -> below
k_asm = win(0.40, 0.58);                          // stay wide until the mount is down
rx = mix(63, 99, k_tilt);
rz = mix(56, 34, win(0.0, 0.62)) + mix(0, 16, win(0.74, 1.0)) - 4 * k_tilt;
dist = mix(mix(1010, 820, k_asm), 760, k_tilt);
target = mix(mix([62, 46, 12], [62, 46, -34], k_asm), [72, 66, -44], k_tilt);

// part timing
e_board = ex(0.10, 0.20);
e_bscrew = ex(0.17, 0.25);
e_sma = ex(0.20, 0.28);
e_ant = ex(0.24, 0.32);
e_probe = ex(0.26, 0.35);
e_lid = ex(0.31, 0.40);
e_lscrew = ex(0.37, 0.45);
e_mount = ex(0.41, 0.50);
e_mscrew = ex(0.47, 0.55);
pole_off = 170 * (1 - win(0.60, 0.72));

module world() {
  color(c_case) box_p();
  translate([0, 0, 34 * e_board]) { board(); battery(); }
  for (h = board_holes) translate([h[0], h[1], pcb_z + 1.6 + 34 * e_board + 22 * e_bscrew]) screw(6);
  color(c_case) translate([0, 0, box_h + 62 * e_lid]) lid_p();
  for (l = lobes) translate([l[0], l[1], box_h + lid_t + 62 * e_lid + 22 * e_lscrew]) screw(16);
  color(c_mount) translate([0, 0, 104 * e_mount]) mount_p();
  for (b = boss_xy) translate([b[0], b[1], plate_z + plate_t + 104 * e_mount + 22 * e_mscrew]) screw(8);
  translate([26 * e_probe, 0, 0]) gland();
  translate([0, 0, -30 * e_probe]) probe();
  if (e_probe == 0) probe_cable();
  translate([0, 0, -14 * e_sma]) sma_hardware();
  translate([0, 0, -14 * e_sma - 16 * e_ant]) antenna();
  if (t > 0.585) translate([0, pole_off, 0]) pole();
  if (pole_off == 0) { hose_clamp(20); hose_clamp(-3); }
}

translate([0, 0, D0 - dist]) rotate([-rx, 0, 0]) rotate([0, 0, -rz]) translate(-target) world();
