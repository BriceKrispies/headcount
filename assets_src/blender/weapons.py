"""Bolt driver, flare pistol, arc cutter and their six fitted parts, measured off reference 02 (side view).

Parts are laid out in the reference's own pixel coordinates (see `Side`), so a number here can be read straight off the
picture. Origin at the trigger, muzzle toward -Y, +Z up, +X the weapon's left side (the side reference 02 shows for the
bolt driver and the flare pistol; it shows the arc cutter's right side).

Fitted parts are authored in the frame of the socket they mount on: origin on the mount face, extending toward local -Y.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh, bpy
from mathutils import Matrix, Vector
import hc

C45 = math.cos(math.radians(45))


def guard(profile, g=.0012):
    """Extra rings just inside every long span of a lathe profile [(radius, z)]. Without them `finish` smears the edge wear
    of the two end rims along the whole length of a cylinder."""
    out = [profile[0]]
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        n = math.hypot(r1 - r0, z1 - z0)
        if n > 3.2 * g:
            for t in (g / n, 1 - g / n): out.append((r0 + (r1 - r0) * t, z0 + (z1 - z0) * t))
        out.append((r1, z1))
    return out


def cyl(r, h, loc=(0, 0, 0), rot=(0, 0, 0), mat="brushed_steel", bevel=.003, sides=32, r2=None, name="cyl"):
    """hc.cyl with guard rings: cylinder or cone along local Z, centred on loc."""
    r2 = r if r2 is None else r2; b = max(min(bevel, h * .45, max(r, .0001) * .4), 0); z = h / 2
    prof = [(0, -z), (r - b, -z), (r, -z + b), (r2, z - b), (r2 - b, z), (0, z)] if b else [(0, -z), (r, -z), (r2, z), (0, z)]
    return hc.lathe(guard(prof), loc, rot, mat, sides, name)


class Side:
    """Reference pixels -> Blender metres. (ox, oy) is the trigger; flip = -1 when the muzzle points right in the picture."""

    def __init__(self, ox, oy, s, flip=1): self.ox, self.oy, self.s, self.flip = ox, oy, s, flip
    def y(self, px): return (px - self.ox) * self.s * self.flip
    def z(self, py): return (self.oy - py) * self.s
    def p(self, px, py, x=0.0): return (x, self.y(px), self.z(py))
    def m(self, d): return d * self.s

    def plate(self, pts, width, mat="gun_steel", x=0.0, bevel=.003, seg=2, holes=(), name="plate"):
        """Side profile [(px, py)] extruded `width` metres across the weapon, centred on X = x."""
        return hc.prism([(self.y(a), self.z(b)) for a, b in pts], width, (x, 0, 0), (0, 0, 90), mat, bevel, seg, name,
                        holes=[[(self.y(a), self.z(b)) for a, b in h] for h in holes])

    def block(self, x0, y0, x1, y1, width, mat="gun_steel", x=0.0, bevel=.003, seg=2, chamfer=0):
        """Rectangle in the side view; chamfer (pixels) cuts its corners."""
        c = chamfer
        pts = [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)] if c else [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        return self.plate(pts, width, mat, x, bevel, seg)

    def rod(self, x0, x1, py, r, mat="gun_steel", x=0.0, bevel=.0015, sides=20, r2=None):
        """Cylinder along the barrel axis from pixel x0 to x1, radius r pixels."""
        a, b = self.y(x0), self.y(x1)
        return cyl(self.m(r), abs(b - a), (x, (a + b) / 2, self.z(py)), (90, 0, 0), mat, bevel, sides, None if r2 is None else self.m(r2))

    def turned(self, profile, py, mat="gun_steel", x=0.0, sides=28):
        """Lathe along the barrel axis: profile [(pixel x, radius px)]; end it at radius 0 or a bore."""
        return hc.lathe(guard([(self.m(r), -self.y(px)) for px, r in profile]), (x, 0, self.z(py)), (90, 0, 0), mat, sides)

    def ring(self, px, py, r, wire, x=0.0, mat="gun_steel"):
        return hc.tube([(x, self.y(px + r * math.cos(t)), self.z(py + r * math.sin(t))) for t in (i * math.tau / 24 for i in range(24))], self.m(wire), mat, 8, closed=True)


def screw(p, axis=(1, 0, 0), r=.005, h=.0025, mat="brushed_steel"):
    """Socket-head screw: a washer, a raised head with a recess and the dark hex inside it, standing on p along axis."""
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis).normalized()).to_matrix().to_4x4(); out = []
    for o in (hc.lathe([(r * 1.3, 0), (r * 1.18, h * .35), (r, h * .35), (r * .92, h), (r * .52, h), (r * .44, h * .45), (0, h * .45)], mat=mat, sides=10),
              hc.cyl(r * .4, h * .3, (0, 0, h * .55), mat="ink_black", bevel=0, sides=6)):
        o.data.transform(Matrix.Translation(p) @ q); out.append(o)
    return hc.join("screw", out)


def screws(points, axis=(1, 0, 0), r=.005, h=.0025, mat="brushed_steel"):
    return hc.join("screws", [screw(p, axis, r, h, mat) for p in points])


def bevel(o, width, seg=2, angle=32):
    bm = bmesh.new(); bm.from_mesh(o.data); hc._bevel(bm, width, seg, angle); bm.to_mesh(o.data); bm.free(); o.data.set_sharp_from_angle(angle=math.radians(35)); return o


def root(name, parts):
    return hc.join(name, parts)


def moving(name, parts, pivot, to):
    o = hc.join(name, parts, pivot); hc.parent(o, to); return o


# ---------------------------------------------------------------- bolt driver
BD = Side(817, 285, .78 / 789)
BD_FACET_Y0, BD_HALF = .052, .046


def facet(t, z, lift=0.0):
    """A point on the canted left-rear face of the shroud that carries the counter."""
    return (BD_HALF - t * C45 + lift * C45, BD_FACET_Y0 + t * C45 + lift * C45, z)


def bd_shroud():
    S = BD
    o = S.plate([(741, 199), (746, 194), (928, 194), (944, 203), (950, 216), (957, 240), (956, 258), (946, 266), (908, 266), (897, 275), (845, 275), (836, 263), (770, 263), (752, 292), (741, 292)], BD_HALF * 2, "yellow_paint", bevel=0)

    def wedge(p, n, rz):
        return hc.box((.4, .4, .4), tuple(Vector(p) + Vector(n) * .2), (0, 0, rz), "yellow_paint", bevel=0)

    hc.cut(o, wedge((BD_HALF, BD_FACET_Y0, .03), (C45, C45, 0), 45), wedge((-BD_HALF, .114, .03), (-C45, C45, 0), -45),
           # the recess on top where the bolt carrier runs
           hc.box((.038, S.m(178), .016), (0, S.y(850), S.z(194)), bevel=0, mat="yellow_paint"),
           # arch under the counter where the stock tube leaves
           cyl(.019, .09, (-.005, .13, S.z(263)), (90, 0, 0), "yellow_paint", bevel=0, sides=20))
    return bevel(o, .0075, 3)


def bolt_driver():
    S = BD; b = []
    # ---- front clamp block holding both barrels
    b.append(S.plate([(191, 210), (200, 201), (219, 201), (226, 209), (226, 291), (218, 299), (200, 299), (191, 290)], .052, "gun_steel", bevel=.004))
    for sx in (1, -1):
        b.append(S.plate([(193, 236), (217, 236), (217, 291), (212, 296), (199, 296), (193, 290)], .003, "yellow_paint", x=sx * .0265, bevel=.001))
        b.append(S.block(193, 204, 222, 229, .0035, "gun_steel", x=sx * .0262, bevel=.0012, chamfer=4))
        b.append(screws([S.p(207, 283, sx * .028)], (sx, 0, 0), .004))
    # top tab with its screws
    b.append(S.plate([(202, 196), (206, 192), (245, 192), (248, 196), (248, 207), (202, 209)], .030, "yellow_paint", bevel=.0018))
    for sx in (1, -1): b.append(screws([S.p(237, 201, sx * .015)], (sx, 0, 0), .0035))
    b.append(S.block(228, 284, 248, 297, .024, "gun_steel", bevel=.002))
    for sx in (1, -1): b.append(screws([S.p(238, 291, sx * .012)], (sx, 0, 0), .0035))
    # ---- mid clamp and the yellow band
    b.append(S.block(376, 210, 398, 259, .050, "gun_steel", bevel=.005, chamfer=3))
    b.append(S.block(376, 260, 398, 291, .044, "gun_steel", bevel=.005, chamfer=3))
    b.append(S.block(397.5, 208, 424, 295, .055, "yellow_paint", bevel=.0075, seg=2, chamfer=4))
    for sx in (1, -1): b.append(screws([S.p(386, 224, sx * .025), S.p(386, 277, sx * .022)], (sx, 0, 0), .0038))
    b.append(screws([S.p(410.5, 208, 0)], (0, 0, 1), .0045))
    # ---- thin upper guide rod on its stanchion
    b.append(S.rod(269, 395, 206, 6.3, "gun_steel")); b.append(S.rod(394, 690, 206, 7.6, "gun_steel"))
    for x0, x1 in ((269, 276), (392, 398), (470, 476)): b.append(S.rod(x0, x1, 206, 8.8, "dark_steel"))
    b.append(S.block(271, 207, 279, 217, .008, "dark_steel", bevel=.001))
    b.append(S.block(471, 209, 479, 217, .008, "dark_steel", bevel=.001))
    # ---- lettered plate clamped round the upper barrel
    b.append(S.block(522, 222, 553, 255, .047, "gun_steel", bevel=.0022, chamfer=2))
    for sx in (1, -1):
        b.append(screws([S.p(529, 249, sx * .0235), S.p(546, 229, sx * .0235)], (sx, 0, 0), .0028))
        b.append(hc.text("D", S.m(12), (sx * .0237, S.y(537), S.z(237)), (90, 0, 90 * sx), "brass", "sign.ttf", .0008))
    # ---- bottom rail box, its struts, the third rod and lug
    b.append(S.block(304, 292, 399, 316, .030, "gun_steel", bevel=.0028))
    for sx in (1, -1):
        b.append(S.block(322, 298, 396, 309, .004, "dark_steel", x=sx * .0155, bevel=.0014))
        b.append(screws([S.p(312, 304, sx * .015)], (sx, 0, 0), .0035))
    for px in (312, 356): b.append(S.block(px, 280, px + 9, 294, .012, "dark_steel", bevel=.0012))
    b.append(S.rod(398, 596, 304, 7.6, "dark_steel")); b.append(S.rod(399, 415, 304, 9.5, "gun_steel")); b.append(S.rod(545, 561, 303, 10.8, "gun_steel"))
    b.append(S.plate([(553, 312), (562, 312), (562, 325), (556, 329), (553, 325)], .016, "gun_steel", bevel=.0016))
    b.append(S.plate([(556, 311), (586, 311), (586, 327), (580, 330), (559, 330), (556, 326)], .026, "gun_steel", bevel=.002))
    for sx in (1, -1): b.append(screws([S.p(571, 320, sx * .013)], (sx, 0, 0), .0038))
    # ---- receiver, front half
    b.append(S.block(591, 263, 648, 306, .052, "gun_steel", bevel=.0035, chamfer=2))
    b.append(S.block(640, 253, 708, 309, .054, "gun_steel", bevel=.004))
    b.append(S.block(560, 250, 706, 266, .030, "dark_steel", bevel=.002))
    for sx in (1, -1): b.append(screws([S.p(599, 298, sx * .026), S.p(599, 271, sx * .026), S.p(638, 271, sx * .026)], (sx, 0, 0), .0042))
    # left: the pad box the return spool clips to
    b.append(S.block(646, 261, 703, 302, .019, "gun_steel", x=.0355, bevel=.0038, chamfer=2))
    b.append(S.block(650, 265, 699, 272, .003, "brushed_steel", x=.0453, bevel=.001))
    b.append(screws([S.p(654, 294, .045), S.p(695, 294, .045)], (1, 0, 0), .0035))
    b.append(S.block(646, 256, 700, 262, .010, "dark_steel", x=.032, bevel=.0014))
    # right: vented access hatch and a loom running forward to the clamp
    b.append(S.block(646, 262, 703, 303, .006, "gun_steel", x=-.030, bevel=.0022, chamfer=4))
    for i in range(5): b.append(S.plate([(656 + i * 8, 270), (660 + i * 8, 270), (655 + i * 8, 292), (651 + i * 8, 292)], .0015, "ink_black", x=-.0334, bevel=0))
    b.append(screws([S.p(651, 298, -.033), S.p(698, 267, -.033)], (-1, 0, 0), .0035))
    b.append(hc.tube([S.p(652, 258, -.028), S.p(620, 259, -.030), S.p(560, 256, -.025), S.p(480, 257, -.022), S.p(426, 253, -.022)], .0036, "cable_black", 8, 6))
    for px in (470, 560, 630): b.append(S.block(px, 250, px + 8, 264, .007, "brushed_steel", x=-.0245, bevel=.001))
    # ---- yellow collar ahead of the frame
    b.append(S.plate([(673, 201), (680, 195), (707, 195), (707, 258), (673, 258)], .058, "yellow_paint", bevel=.007))
    for sx in (1, -1): b.append(screws([S.p(697, 207, sx * .029)], (sx, 0, 0), .004))
    # ---- black frame ring
    b.append(S.plate([(706, 197), (711, 187), (722, 181), (752, 182), (752, 191), (743, 195), (743, 321), (734, 327), (712, 327), (706, 320)], .074, "gun_steel", bevel=.0045))
    for sx in (1, -1):
        b.append(S.block(712, 190, 735, 318, .004, "dark_steel", x=sx * .0375, bevel=.0014, chamfer=5))
        b.append(S.block(704, 236, 725, 245, .007, "gun_steel", x=sx * .040, bevel=.0014))
        b.append(S.block(706, 262, 722, 268, .005, "gun_steel", x=sx * .0395, bevel=.001))
        b.append(screws([S.p(724, 202, sx * .0393), S.p(724, 309, sx * .0393)], (sx, 0, 0), .0045))
    # ---- optic-like sight tube, offset to the right
    X = -.016
    b.append(S.turned([(594, 0), (594, 8.5), (597, 10.5), (622, 10.5), (625, 8), (625, 0)], 183.5, "gun_steel", X))
    b.append(S.turned([(593.2, 0), (593.2, 6.2), (596, 6.2), (596, 0)], 183.5, "screen_dark", X))
    b.append(S.rod(624, 690, 185, 6.6, "gun_steel", X))
    for px in (601, 618): b.append(S.rod(px, px + 2.5, 183.5, 11.3, "dark_steel", X, .0007))
    b.append(S.block(684, 178, 716, 195, .022, "gun_steel", x=X, bevel=.0025, chamfer=2))
    b.append(S.block(608, 190, 616, 201, .014, "dark_steel", x=X / 2, bevel=.001))
    b.append(screws([S.p(694, 187, X + .011)], (1, 0, 0), .0032)); b.append(screws([S.p(694, 187, X - .011)], (-1, 0, 0), .0032))
    b.append(screws([S.p(706, 178, X)], (0, 0, 1), .0032))
    # ---- shroud
    b.append(bd_shroud())
    # guide strips and rear stop for the carrier
    for sx in (1, -1):
        b.append(S.block(756, 191.5, 932, 197, .0045, "dark_steel", x=sx * .0198, bevel=.001))
        b.append(screws([S.p(px, 191.5, sx * .0198) for px in (762, 925)], (0, 0, 1), .0022))
    b.append(S.block(929, 187, 939, 197, .040, "gun_steel", bevel=.002))
    b.append(S.block(750, 196, 940, 204, .034, "dark_steel", bevel=.001))
    # double slash
    for off in (0, 18.5):
        b.append(S.plate([(781 + off, 250), (793 + off, 250), (814 + off, 210), (802 + off, 210)], .0016, "sign_paint", x=BD_HALF + .0003, bevel=.0003))
    # left face fasteners and seam
    b.append(screws([S.p(748, 286, BD_HALF), S.p(749, 203, BD_HALF), S.p(866, 202, BD_HALF)], (1, 0, 0), .0042))
    b.append(S.block(757, 255, 832, 257, .001, "dark_steel", x=BD_HALF, bevel=.0003))
    # right face: hatch, stencil, fasteners
    b.append(S.plate([(764, 208), (858, 208), (866, 216), (866, 250), (858, 256), (764, 256), (758, 250), (758, 214)], .0024, "yellow_paint", x=-BD_HALF - .0008, bevel=.001))
    b.append(screws([S.p(a, c, -BD_HALF - .002) for a in (766, 856) for c in (215, 249)], (-1, 0, 0), .0038))
    b.append(hc.text("BD-2  No 0417", S.m(11), (-BD_HALF - .0024, S.y(812), S.z(222)), (90, 0, -90), "ink_black", "mono.ttf", .0006))
    for i in range(4): b.append(S.block(786 + i * 14, 236, 793 + i * 14, 249, .0012, "ink_black", x=-BD_HALF - .0021, bevel=.0004))
    for off in (0, 13): b.append(S.plate([(880 + off, 252), (887 + off, 252), (899 + off, 228), (892 + off, 228)], .0016, "sign_paint", x=-BD_HALF - .0003, bevel=.0003))
    b.append(screws([S.p(875, 202, -BD_HALF), S.p(915, 258, -BD_HALF), S.p(748, 286, -BD_HALF)], (-1, 0, 0), .0042))
    # ---- counter on the canted face: bezel, recess, glass, screws
    n = (C45, C45, 0); tc, zc = .0545, S.z(229)
    outer = hc.rounded_rect(.088, .046, .010, 1); inner = hc.rounded_rect(.064, .028, .004, 2)
    b.append(hc.prism(outer, .0075, facet(tc, zc, .0034), (0, 0, 135), "dark_steel", .0022, 2, holes=[inner]))
    b.append(hc.prism(hc.rounded_rect(.072, .035, .006, 2), .0032, facet(tc, zc, .0072), (0, 0, 135), "gun_steel", .001, 1, holes=[inner]))
    b.append(hc.box((.066, .003, .030), facet(tc, zc, .0012), (0, 0, 135), "screen_dark", .0005))
    b.append(screws([facet(tc + s * .0385, zc - .0165, .007) for s in (1, -1)] + [facet(tc - .0385, zc + .0165, .007)], n, .0042))
    b.append(screw(facet(.004, S.z(204), 0), n, .0036))
    # ---- short stock tube below the counter
    zt, xt = S.z(263), -.005
    for r, y0, y1, mat in ((.0158, .086, .148, "gun_steel"), (.0182, .112, .121, "dark_steel"), (.0176, .140, .152, "dark_steel"), (.0138, .150, .155, "rubber_black")):
        b.append(cyl(r, y1 - y0, (xt, (y0 + y1) / 2, zt), (90, 0, 0), mat, .0018, 28))
    b.append(S.block(900, 250, 930, 268, .016, "dark_steel", x=xt, bevel=.002))
    # ---- lower frame and trigger guard
    hole = [(a, c) for a, c in _rr(770.5, 267, 834.5, 312, 10)]
    b.append(S.plate([(741, 289), (752, 289), (770, 261), (837, 261), (846, 273), (906, 273), (904, 282), (862, 284), (849, 314), (841, 321), (741, 321)], .046, "dark_steel", bevel=.003, holes=[hole]))
    for sx in (1, -1):
        b.append(screws([S.p(756, 311, sx * .023), S.p(856, 278, sx * .023)], (sx, 0, 0), .0045))
        b.append(S.block(744, 297, 749, 318, .002, "gun_steel", x=sx * .023, bevel=.0006))
    b.append(S.plate([(771, 309), (834, 309), (838, 318), (774, 320)], .052, "gun_steel", bevel=.0025))
    # ---- grip: rubber body, raised ridges, steel heel
    b.append(S.plate([(846, 281), (901, 280), (910, 296), (933, 349), (929, 354), (866, 364), (859, 331), (843, 317), (849, 306)], .036, "rubber_black", bevel=.011, seg=3))
    for k in range(7):
        a = 305 + k * 7.4; lx = 854 + (a - 305) * .2; rx = 902 + k * 3.4
        for sx in (1, -1): b.append(hc.tube([S.p(lx + 3, a, sx * .0172), S.p((lx + rx) / 2, a - 6, sx * .0186), S.p(rx, a - 12, sx * .0172)], .0026, "rubber_black", 8, 4))
        b.append(hc.tube([S.p(rx + 3, a - 12, x) for x in (-.012, 0, .012)], .0022, "rubber_black", 6))
    b.append(S.plate([(860, 357), (932, 346), (946, 351), (948, 361), (867, 375), (861, 369)], .042, "gun_steel", bevel=.0035))
    for sx in (1, -1): b.append(screws([S.p(876, 366, sx * .021)], (sx, 0, 0), .0035))
    r = root("bolt_driver", b)

    # ---- barrels, sliding in the clamp bores
    u = [S.turned([(196, 0), (196, 7), (168, 7), (168, 11), (171, 13.5), (232, 13.5), (232, 19), (235, 21.5), (246, 21.5), (249, 18.6), (424, 18.6), (424, 21), (427, 22.5), (434, 22.5), (437, 19), (437, 0)], 233, "gun_steel")]
    u.append(S.turned([(167.2, 0), (167.2, 6.9), (170, 6.9), (170, 0)], 233, "ink_black"))
    for px in (262, 268, 360): u.append(S.rod(px, px + 3, 233, 19.3, "dark_steel", bevel=.0006))
    oc = cyl(S.m(21.6), S.y(700) - S.y(435), (0, (S.y(700) + S.y(435)) / 2, S.z(234)), (90, 0, 0), "gun_steel", .0028, 8)
    oc.data.transform(Matrix.Translation((0, 0, S.z(233.5))) @ Matrix.Rotation(math.radians(22.5), 4, "Y") @ Matrix.Translation((0, 0, -S.z(233.5)))); u.append(oc)
    for sx in (1, -1): u.append(S.block(449, 236, 520, 240, .0022, "dark_steel", x=sx * .0199, bevel=.0009))
    for sx in (1, -1): u.append(S.block(562, 226, 622, 241, .0022, "gun_steel", x=sx * .019, bevel=.0009))
    moving("rail_upper", u, S.p(410, 233), r)
    l = [S.turned([(196, 0), (196, 6), (168, 6), (168, 10.5), (171, 13), (222, 13), (222, 14), (225, 15.8), (253, 15.8), (256, 10.2), (520, 10.2), (520, 12), (523, 13.6), (536, 13.6), (538, 12.2), (582, 12.2), (584, 14), (590, 14), (590, 9), (660, 9), (660, 0)], 272, "gun_steel")]
    l.append(S.turned([(167.2, 0), (167.2, 5.9), (170, 5.9), (170, 0)], 272, "ink_black"))
    for px in (236, 242, 300, 548, 560): l.append(S.rod(px, px + 2.5, 272, 16.4 if px < 250 else 11 if px < 500 else 13, "dark_steel", bevel=.0006))
    moving("rail_lower", l, S.p(410, 272), r)

    # ---- carrier with its cocking ears
    c = [S.block(772, 187.5, 868, 204, .033, "dark_steel", bevel=.0028)]
    c.append(S.block(800, 183, 864, 189, .026, "gun_steel", bevel=.0018, chamfer=2))
    for i in range(5): c.append(S.block(806 + i * 11, 181.4, 811 + i * 11, 184, .022, "dark_steel", bevel=.0006))
    c.append(S.block(757, 184, 783, 193, .030, "gun_steel", bevel=.0022, chamfer=2))
    for sx in (1, -1): c.append(S.block(760, 185, 768, 190, .006, "dark_steel", x=sx * .0175, bevel=.001))
    c.append(screws([S.p(792, 187.5, 0), S.p(866, 187.5, 0)], (0, 0, 1), .0035))
    moving("bolt_carrier", c, S.p(820, 195), r)

    moving("trigger", [S.plate([(811, 262), (827, 262), (829, 279), (825, 292), (816, 302), (807, 307), (806, 304), (812, 295), (815, 284), (811, 274)], .009, "gun_steel", bevel=.002)], S.p(819, 265), r)

    m = [S.block(657, 262, 693, 322, .028, "gun_steel", bevel=.003)]
    m.append(S.plate([(659, 309), (692, 309), (692, 332), (687, 337), (662, 337), (659, 333)], .034, "dark_steel", bevel=.0028))
    for sx in (1, -1):
        m.append(S.block(669, 318, 681, 330, .003, "gun_steel", x=sx * .0175, bevel=.001))
        m.append(screws([S.p(675, 327, sx * .0185)], (sx, 0, 0), .0022))
    moving("magazine", m, S.p(675, 290), r)

    hc.socket("socket_muzzle", S.p(167, 233), to=r)
    hc.socket("socket_mod_a", S.p(170, 233), to=r)
    hc.socket("socket_mod_b", S.p(674, 282, .0452), (0, 0, 90), to=r)
    hc.socket("socket_grip_r", S.p(886, 318), to=r)
    hc.socket("socket_grip_l", S.p(545, 312), to=r)
    hc.socket("socket_display", facet(tc, zc, .0032), (0, 0, 135), to=r)
    return r


def _rr(x0, y0, x1, y1, rad, n=5):
    return hc.rounded_rect(x1 - x0, y1 - y0, rad, n, ((x0 + x1) / 2, (y0 + y1) / 2))


# ---------------------------------------------------------------- flare pistol
FL = Side(258, 478, .20 / 201.5)


def fl_px(cx, cy): return (150 + cx / 6, 395 + cy / 6)  # reference crop at 6x


def soft(points, per=4, closed=True):
    """Catmull-Rom through a 2D outline."""
    p = [Vector((*q, 0)) for q in points]; n = len(p); out = []
    for i in range(n if closed else n - 1):
        a, b, c, d = (p[(i + k) % n] if closed else p[min(max(i + k, 0), n - 1)] for k in (-1, 0, 1, 2))
        for k in range(per):
            t = k / per; v = .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3); out.append((v.x, v.y))
    return out if closed else out + [tuple(points[-1])]


def flare_pistol():
    S = FL; b = []
    frame = [(645, 72), (800, 76), (842, 100), (866, 140), (905, 152), (960, 175), (1040, 215), (1100, 262), (1160, 340), (1215, 430), (1250, 530), (1256, 630), (1232, 700), (1170, 752), (1070, 772), (1000, 748), (960, 700), (935, 590), (905, 490), (860, 445), (805, 440), (762, 470), (742, 560), (700, 605), (630, 628), (500, 628), (428, 598), (392, 535), (378, 440), (320, 412), (320, 350), (350, 332), (645, 332)]
    hole = [(700, 440), (714, 462), (718, 540), (700, 578), (650, 598), (500, 598), (445, 580), (420, 535), (422, 462), (446, 428), (660, 424)]
    frame = frame[:8] + soft(frame[8:26], 3, False) + frame[26:]
    b.append(S.plate([fl_px(*q) for q in frame], .0235, "orange_paint", bevel=.004, seg=2, holes=[[fl_px(*q) for q in soft(hole, 3)]]))
    # breech face and rear sight ears
    b.append(S.block(*fl_px(636, 80), *fl_px(668, 300), .030, "orange_paint", bevel=.006, chamfer=5))
    for sx in (1, -1): b.append(S.plate([fl_px(*q) for q in ((800, 74), (866, 92), (866, 130), (812, 112))], .004, "orange_paint", x=sx * .0075, bevel=.001))
    # grip panels
    panel = [(880, 372), (910, 318), (960, 275), (1030, 258), (1098, 290), (1165, 380), (1212, 480), (1228, 590), (1204, 672), (1130, 715), (1010, 718), (978, 668), (962, 545), (925, 455), (882, 420)]
    for sx in (1, -1):
        b.append(S.plate([fl_px(*q) for q in soft(panel, 4)], .0085, "plastic_black", x=sx * .0125, bevel=.0036, seg=2))
        # chequering
        for i in range(-6, 7):
            for j in range(-5, 6):
                px, py = 1070 + i * 26 + j * 13, 505 + j * 36
                if _inside((px, py), [(920, 380), (970, 310), (1050, 300), (1140, 390), (1195, 500), (1200, 620), (1150, 680), (1020, 690), (985, 560), (940, 440)]) and (px - 955) ** 2 + (py - 355) ** 2 > 2500:
                    b.append(S.block(*fl_px(px - 5, py - 5), *fl_px(px + 5, py + 5), .0012, "plastic_black", x=sx * .0169, bevel=.0004, seg=1))
        b.append(screws([S.p(*fl_px(955, 355), sx * .0168)], (sx, 0, 0), .0042, .0016))
        for q, r in (((382, 368), .0036), ((608, 370), .0030), ((750, 360), .0034)):
            b.append(screws([S.p(*fl_px(*q), sx * .0118)], (sx, 0, 0), r, .0018))
        b.append(screws([S.p(*fl_px(778, 160), sx * .0118)], (sx, 0, 0), .0055, .003))
        # raised bead round the guard
        b.append(hc.tube([S.p(*fl_px(*q), sx * .0108) for q in ((330, 420), (378, 440), (394, 535), (432, 597), (500, 627), (630, 627), (700, 604), (742, 560), (763, 470), (806, 440), (862, 446), (906, 492), (936, 590), (962, 700), (1002, 747), (1070, 771), (1168, 751), (1231, 699), (1254, 630), (1248, 530), (1214, 431), (1100, 264), (960, 176), (868, 140))], .0016, "orange_paint", 6, 3))
    # lanyard stud and ring
    b.append(S.block(*fl_px(1170, 690), *fl_px(1215, 735), .009, "gun_steel", bevel=.002))
    b.append(S.ring(*fl_px(1238, 742), 9.0, 2.0, mat="brushed_steel"))
    r = root("flare_pistol", b)

    py = fl_px(0, 213)[1]
    px = lambda cx: fl_px(cx, 0)[0]
    rad = lambda d: d / 6
    br = [S.turned([(px(652), 0), (px(652), rad(100)), (px(150), rad(100)), (px(152), rad(131)), (px(140), rad(138)), (px(100), rad(140)), (px(92), rad(132)), (px(92), rad(112)), (px(100), rad(108)), (px(520), rad(104)), (px(520), 0)], py, "orange_paint", sides=40)]
    # bore liner, outer tube and breech ring
    br.append(S.turned([(px(96), rad(106)), (px(515), rad(102)), (px(515), 0)], py, "dark_steel", sides=32))
    br.append(S.turned([(px(152), rad(118)), (px(152), rad(131)), (px(590), rad(131)), (px(590), rad(118))], py, "orange_paint", sides=40))
    br.append(S.turned([(px(588), rad(125)), (px(590), rad(140)), (px(600), rad(146)), (px(632), rad(146)), (px(638), rad(138)), (px(638), rad(120))], py, "orange_paint", sides=40))
    br.append(S.block(*fl_px(325, 318), *fl_px(600, 345), .016, "orange_paint", bevel=.0015))
    br.append(S.block(*fl_px(360, 300), *fl_px(470, 330), .020, "orange_paint", bevel=.0022))
    barrel = moving("barrel", br, S.p(*fl_px(382, 368)), r)

    moving("hammer", [S.plate([fl_px(*q) for q in ((806, 145), (822, 96), (862, 82), (898, 58), (918, 64), (920, 92), (890, 116), (872, 150), (846, 168))], .011, "orange_paint", bevel=.0025),
                      S.block(*fl_px(888, 58), *fl_px(922, 84), .017, "orange_paint", bevel=.0018),
                      S.rod(*[fl_px(c, 0)[0] for c in (826, 862)], fl_px(0, 140)[1], 4.5, "gun_steel")], S.p(*fl_px(836, 140)), r)
    moving("trigger", [S.plate([fl_px(*q) for q in ((590, 405), (660, 405), (668, 470), (658, 520), (628, 558), (592, 578), (586, 570), (614, 542), (628, 500), (622, 450))], .007, "gun_steel", bevel=.0015)], S.p(*fl_px(622, 420)), r)

    hc.socket("socket_muzzle", S.p(px(90), py), to=r)
    hc.socket("socket_mod_a", S.p(px(588), py), to=r)
    hc.socket("socket_mod_b", S.p(px(96), py), to=r)
    hc.socket("socket_grip_r", S.p(*fl_px(1070, 500)), to=r)
    hc.socket("socket_display", S.p(px(652), py), to=r)
    return r


def _inside(p, poly):
    x, y = p; c = False
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax: c = not c
    return c


# ---------------------------------------------------------------- arc cutter
AC = Side(752, 478, .60 / 547, -1)


def ac_px(cx, cy): return (400 + cx / 4, 390 + cy / 4)  # reference crop at 4x


AXIS = ac_px(0, 216)[1]


def arc_cutter():
    S = AC; P = lambda *q: [ac_px(*a) for a in q]; X = lambda c: ac_px(c, 0)[0]; Y = lambda c: ac_px(0, c)[1]
    b = []; W = .056
    # ---- cell housing: chamfered slab, raised side skins, bumps
    b.append(S.plate(P((222, 140), (236, 126), (778, 124), (840, 156), (840, 318), (806, 326), (332, 326), (312, 356), (238, 356), (222, 340)), W, "brushed_steel", bevel=.0065, seg=1))
    for sx in (1, -1):
        b.append(S.plate(P((232, 150), (242, 136), (774, 134), (830, 163), (830, 312), (800, 316), (330, 316), (306, 346), (244, 346), (232, 334)), .004, "brushed_steel", x=sx * (W / 2), bevel=.0014))
    b.append(S.block(X(274), Y(100), X(322), Y(130), .030, "gun_steel", bevel=.002))
    b.append(S.plate(P((772, 126), (776, 88), (838, 86), (846, 96), (846, 156), (800, 140)), .040, "gun_steel", bevel=.0025))
    # a lid rail along the top (seen from behind)
    for sx in (1, -1): b.append(S.block(X(360), Y(112), X(740), Y(127), .006, "gun_steel", x=sx * .015, bevel=.0015))
    b.append(S.block(X(380), Y(116), X(720), Y(127), .022, "dark_steel", bevel=.0012))
    b.append(screws([S.p(X(c), Y(112), sx * .015) for c in (375, 725) for sx in (1, -1)], (0, 0, 1), .0028))
    xs = W / 2 + .0022

    def slots(c0, sx):
        for i in range(5):
            c = c0 + i * 46
            b.append(S.plate(P((c, 158), (c + 20, 158), (c + 54, 248), (c + 44, 254), (c + 34, 248)), .002, "ink_black", x=sx * (xs - .0006), bevel=.0006))
            for d in (-5, 25): b.append(hc.tube([S.p(*ac_px(c + d, 157), sx * xs), S.p(*ac_px(c + d + 34, 250), sx * xs)], .0009, "gun_steel", 6))

    def warning(c, cy, sx):
        b.append(S.plate(P((c, cy + 52), (c + 33, cy - 2), (c + 66, cy + 52)), .0014, "yellow_paint", x=sx * xs, bevel=.0004))
        b.append(S.plate(P((c + 27, cy + 16), (c + 41, cy + 16), (c + 33, cy + 31), (c + 40, cy + 31), (c + 26, cy + 48), (c + 31, cy + 34), (c + 24, cy + 34)), .0008, "ink_black", x=sx * (xs + .0008), bevel=0))

    # right side as reference 02: triangle at the rear, slots ahead of it
    slots(322, -1); warning(246, 190, -1)
    b.append(screws([S.p(*ac_px(c, cy), -xs) for c, cy in ((264, 322), (772, 266), (808, 160))], (-1, 0, 0), .0042))
    # left side as the first-person view: triangle forward, slots behind it, gauge below
    slots(420, 1); warning(704, 150, 1)
    gx, gy = (ac_px(468, 0)[0], Y(292))
    gc = Vector(S.p(gx, gy, xs))
    outer = hc.rounded_rect(.074, .030, .008, 2); inner = hc.rounded_rect(.058, .018, .003, 2)
    b.append(hc.prism(outer, .0065, tuple(gc + Vector((.0022, 0, 0))), (0, 0, 90), "gun_steel", .0018, 2, holes=[inner]))
    b.append(hc.box((.0024, .061, .021), tuple(gc + Vector((.0006, 0, 0))), mat="screen_dark", bevel=.0003))
    b.append(screws([S.p(*ac_px(c, cy), xs) for c, cy in ((264, 322), (640, 296), (808, 160), (262, 156))], (1, 0, 0), .0042))
    # ---- rear hose loop and lower clamp
    loop = [S.p(*ac_px(*q)) for q in ((232, 192), (170, 188), (105, 205), (60, 250), (56, 305), (82, 350), (125, 378), (168, 384))]
    b.append(hc.hose(loop, .0105, "cable_black", ribs=190))
    for c0, c1, r, mat in ((188, 224, 14.5, "gun_steel"), (164, 190, 13, "dark_steel")):
        b.append(S.rod(X(c0), X(c1), Y(192), r, mat))
    b.append(S.plate(P((140, 310), (152, 292), (196, 290), (196, 424), (150, 424), (140, 412)), .036, "gun_steel", bevel=.003))
    b.append(S.rod(X(190), X(240), Y(394), 7.5, "gun_steel"))
    b.append(S.plate(P((236, 340), (300, 340), (300, 418), (290, 428), (236, 428)), .032, "gun_steel", bevel=.0028))
    b.append(screws([S.p(*ac_px(167, 338), sx * .018) for sx in (1,)], (1, 0, 0), .0045)); b.append(screws([S.p(*ac_px(167, 338), -.018)], (-1, 0, 0), .0045))
    # ---- spine: collar, brass-yellow band, ribbed grip
    b.append(S.turned([(X(836), 0), (X(836), 19), (X(842), 21), (X(888), 21), (X(890), 19), (X(890), 0)], AXIS, "dark_steel"))
    b.append(S.turned([(X(888), 0), (X(888), 18), (X(894), 20.3), (X(958), 20.3), (X(964), 18), (X(964), 0)], AXIS, "yellow_paint"))
    b.append(S.turned([(X(962), 0), (X(962), 19), (X(1284), 19), (X(1284), 0)], AXIS, "rubber_black"))
    for i in range(6):
        c = 976 + i * 51
        b.append(S.turned([(X(c), 18), (X(c + 4), 21.4), (X(c + 36), 21.4), (X(c + 42), 18)], AXIS, "rubber_black"))
    # ---- rear plate of the guard, its loop, the ceramic stack and the fork plate
    b.append(S.block(X(1282), Y(110), X(1354), Y(336), .050, "gun_steel", bevel=.0045, chamfer=3))
    for sx in (1, -1): b.append(screws([S.p(*ac_px(1316, 154), sx * .025), S.p(*ac_px(1316, 298), sx * .025)], (sx, 0, 0), .0046))
    b.append(hc.tube([S.p(*ac_px(*q)) for q in ((1322, 325), (1338, 380), (1368, 408), (1420, 418), (1630, 418), (1682, 405), (1712, 370), (1720, 290))], .0072, "gun_steel", 12, 5))
    b.append(S.turned([(X(1352), 0), (X(1352), 16), (X(1424), 16), (X(1424), 0)], AXIS, "gun_steel"))
    b.append(S.turned([(X(1356), 17.5), (X(1372), 18.5), (X(1376), 16)], AXIS, "dark_steel"))
    core = [(X(1420), 0), (X(1420), 19), (X(1630), 19), (X(1630), 0)]
    b.append(S.turned(core, Y(207), "ceramic"))
    for c, w in ((1424, 52), (1493, 54), (1570, 56)):
        b.append(S.turned([(X(c), 18), (X(c + 1), 23), (X(c + 5), 26.3), (X(c + 12), 28.4), (X(c + w / 2), 29.3), (X(c + w - 12), 28.4), (X(c + w - 5), 26.3), (X(c + w - 1), 23), (X(c + w), 18)], Y(207), "ceramic", sides=40))
    b.append(S.turned([(X(1626), 0), (X(1626), 15), (X(1632), 17.5), (X(1688), 17.5), (X(1692), 15), (X(1692), 0)], AXIS, "dark_steel"))
    b.append(S.block(X(1690), Y(100), X(1750), Y(300), .048, "gun_steel", bevel=.0045, chamfer=4))
    for sx in (1, -1): b.append(screws([S.p(*ac_px(1720, 130), sx * .024), S.p(*ac_px(1720, 272), sx * .024)], (sx, 0, 0), .0042))
    # fork pivot cheeks and the centre contact
    for sx in (1, -1):
        b.append(S.plate(P((1745, 120), (1782, 128), (1794, 160), (1794, 262), (1782, 292), (1745, 296)), .006, "dark_steel", x=sx * .0125, bevel=.0015))
        b.append(screws([S.p(*ac_px(1768, 152), sx * .0155), S.p(*ac_px(1768, 266), sx * .0155)], (sx, 0, 0), .005, .003))
    b.append(S.plate(P((1748, 188), (1800, 184), (1808, 196), (1850, 196), (1856, 206), (1856, 222), (1846, 230), (1808, 228), (1800, 238), (1748, 236)), .012, "gun_steel", bevel=.002))
    b.append(S.rod(X(1822), X(1842), Y(211), 3.2, "brass"))
    # trigger housing under the rear plate
    b.append(S.block(X(1354), Y(280), X(1384), Y(318), .020, "dark_steel", bevel=.002))
    r = root("arc_cutter", b)

    def prong(name, pts, pivot, tip0, tip1, socket):
        path = [S.p(*ac_px(*q)) for q in pts]
        o = [hc.sweep(path, [(-.0058, -.0048), (-.0038, -.0072), (.0038, -.0072), (.0058, -.0048), (.0058, .0048), (.0038, .0072), (-.0038, .0072), (-.0058, .0048)], "brushed_steel", up=(1, 0, 0))]
        a, c = Vector(S.p(*ac_px(*tip0))), Vector(S.p(*ac_px(*tip1))); d = (c - a); q = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4(); n = d.length
        tip = hc.lathe([(0, 0), (.0092, 0), (.0098, .004), (.0098, n * .30), (.0080, n * .33), (.0088, n * .38), (.0070, n * .55), (.0016, n * .97), (0, n)], mat="brass", sides=24)
        tip.data.transform(Matrix.Translation(a) @ q); o.append(tip)
        o.append(cyl(.0088, .016, S.p(*ac_px(*pivot)), (0, 90, 0), "gun_steel", .0015, 24))
        m = moving(name, o, S.p(*ac_px(*pivot)), r); hc.socket(socket, tuple(c), to=m)

    prong("prong_upper", [(1766, 152), (1815, 140), (1868, 88), (1900, 66), (1945, 58), (2000, 66), (2112, 98)], (1768, 152), (2104, 96), (2226, 132), "socket_arc_a")
    prong("prong_lower", [(1766, 266), (1815, 276), (1868, 326), (1902, 348), (1948, 352), (2002, 344), (2112, 310)], (1768, 266), (2104, 312), (2226, 270), "socket_arc_b")
    moving("trigger", [S.plate(P((1366, 268), (1394, 268), (1400, 330), (1412, 366), (1420, 384), (1412, 390), (1396, 374), (1380, 344)), .009, "dark_steel", bevel=.002)], S.p(*ac_px(1380, 290)), r)

    hc.socket("socket_mod_a", S.p(*ac_px(760, 290), xs), (0, 0, 90), to=r)
    hc.socket("socket_mod_b", S.p(X(968), AXIS), to=r)
    hc.socket("socket_grip_r", S.p(X(1130), AXIS), to=r)
    hc.socket("socket_grip_l", S.p(*ac_px(520, 326)), to=r)
    hc.socket("socket_display", tuple(gc + Vector((.0022, 0, 0))), (0, 0, 90), to=r)
    return r


# ---------------------------------------------------------------- fitted parts
def _y(r, y0, y1, mat, bv=.0015, sides=32, x=0, z=0, r2=None):
    """Cylinder along Y between y0 and y1."""
    return cyl(r, abs(y1 - y0), (x, (y0 + y1) / 2, z), (90, 0, 0), mat, bv, sides, r2)


def _turn(profile, mat="gun_steel", sides=28):
    """profile [(forward distance, radius)] revolved round the forward (-Y) axis."""
    return hc.lathe(guard([(r, f) for f, r in profile]), rot=(90, 0, 0), mat=mat, sides=sides)


def locking_head():
    """Castellated collar with a brass band, proportioned from the loose part in reference 02: four long teeth, a ribbed
    collar, the yellow band, a shoulder and the mount spigot."""
    b = [_turn([(-.012, 0), (-.012, .0165), (-.008, .0232), (.010, .0232), (.012, .021), (.012, 0)], "gun_steel")]
    b.append(_turn([(.010, .030), (.013, .0355), (.017, .0355)], "dark_steel"))
    b.append(_turn([(.0165, .037), (.0185, .0388), (.0285, .0388), (.0305, .037)], "yellow_paint"))
    b.append(_turn([(.030, .034), (.032, .0368), (.035, .0368), (.036, .034), (.038, .034), (.039, .0392), (.043, .0392), (.045, .038), (.050, .038), (.052, .035), (.052, .014), (.043, .012), (.043, 0)], "gun_steel"))
    b.append(_turn([(.0435, 0), (.0435, .0115), (.0445, 0)], "ink_black"))
    for a in (45, 135, 225, 315):
        t = hc.prism([(-.0125, .023), (.0125, .023), (.0150, .033), (.0100, .0390), (-.0100, .0390), (-.0150, .033)], .033, (0, -.0665, 0), (0, 0, 0), "gun_steel", .002, 1)
        t.data.transform(Matrix.Rotation(math.radians(a), 4, "Y")); b.append(t)
        k = hc.box((.014, .012, .006), (0, -.075, .0218), mat="brushed_steel", bevel=.0012)
        k.data.transform(Matrix.Rotation(math.radians(a), 4, "Y")); b.append(k)
    for a in (0, 90, 180, 270):
        ax = Matrix.Rotation(math.radians(a), 3, "Y") @ Vector((0, 0, 1)); b.append(screw((ax.x * .0374, -.047, ax.z * .0374), ax, .0036, .002))
    return root("locking_head", b)


def spring(r, pitch, turns, wire, loc, rot, mat="brushed_steel"):
    """A lighter hc.coil for small parts."""
    o = hc.tube([(r * math.cos(i * math.tau / 10), r * math.sin(i * math.tau / 10), i * pitch / 10) for i in range(int(turns * 10) + 1)], wire, mat, 5)
    o.data.transform(Matrix.Translation(loc) @ hc._rot(rot)); return o


def return_spool():
    """A small cable drum on a saddle with a folding crank. Mount face at the origin, outward is -Y."""
    b = [hc.box((.050, .006, .036), (0, -.003, 0), mat="dark_steel", bevel=.0018)]
    b.append(screws([(x, -.006, z) for x, z in ((-.020, .013), (.020, -.013))], (0, -1, 0), .0028))
    b.append(_y(.012, -.006, -.014, "gun_steel"))
    b.append(_y(.033, -.012, -.016, "gun_steel", .0012, 28))
    b.append(_y(.020, -.016, -.034, "dark_steel", sides=20))
    b.append(spring(.0222, .0026, 6.4, .00135, (0, -.0336, 0), (-90, 0, 0)))
    b.append(_y(.033, -.034, -.038, "gun_steel", .0012, 28))
    b.append(_y(.0265, -.038, -.0395, "yellow_paint", .0006, 24))
    for i in range(5):
        a = i * math.tau / 5; b.append(_y(.0052, -.0392, -.0402, "ink_black", 0, 10, .0175 * math.cos(a), .0175 * math.sin(a)))
    b.append(_y(.0085, -.039, -.045, "gun_steel"))
    b.append(screw((0, -.045, 0), (0, -1, 0), .0042))
    # crank arm and knob
    b.append(hc.prism([(-.006, -.005), (.030, -.0038), (.033, 0), (.030, .0038), (-.006, .005)], .003, (0, -.0465, 0), (0, -38, 0), "brushed_steel", .001, 1))
    cx, cz = .029 * math.cos(math.radians(38)), .029 * math.sin(math.radians(38))
    b.append(_y(.0028, -.046, -.054, "gun_steel", .0006, 12, cx, cz)); b.append(_y(.0062, -.052, -.066, "rubber_black", .0025, 20, cx, cz))
    # fairlead toward the muzzle (local -X is the weapon's front on a left-side socket) with the cable end
    b.append(hc.box((.018, .014, .008), (-.031, -.017, -.026), mat="gun_steel", bevel=.0018))
    b.append(hc.tube([(-.004, -.026, -.022), (-.026, -.020, -.0262), (-.046, -.016, -.027)], .0012, "brushed_steel", 8, 6))
    b.append(cyl(.0036, .008, (-.046, -.016, -.027), (0, 90, 0), "brass", .001, 16))
    return root("return_spool", b)


def long_burn_sleeve():
    """Finned heat sleeve slipping over the flare barrel. Origin on the barrel's rear ring, extends forward 0.07."""
    b = [_turn([(.001, .0232), (.001, .0265), (.069, .0265), (.069, .0232)], "dark_steel", 24)]
    for i in range(8):
        f = .0095 + i * .007
        b.append(hc.lathe([(.0262, f), (.0302, f + .0006), (.0302, f + .0028), (.0262, f + .0036)], rot=(90, 0, 0), mat="gun_steel", sides=24))
    for f0, f1 in ((.001, .008), (.064, .071)):
        b.append(_turn([(f0, .0255), (f0 + .001, .0312), (f1 - .001, .0312), (f1, .0255)], "brass" if f0 > .03 else "gun_steel", 24))
    # pinch clamp under the sleeve
    b.append(hc.box((.012, .010, .012), (0, -.0045, -.0335), mat="gun_steel", bevel=.0018)); b.append(screw((.006, -.0045, -.034), (1, 0, 0), .0032))
    for sx in (1, -1): b.append(hc.box((.003, .052, .006), (sx * .0295, -.035, 0), mat="yellow_paint", bevel=.001))
    return root("long_burn_sleeve", b)


def impact_cap():
    """Sprung claw ring clipped on the muzzle rim."""
    b = [_turn([(-.012, .0246), (-.012, .0275), (.008, .0285), (.011, .026), (.011, .0205), (.004, .0205), (.004, .0246)], "gun_steel")]
    b.append(_turn([(-.006, .0283), (-.005, .0298), (.001, .0298), (.002, .0283)], "brass"))
    for i in range(4):
        a = math.radians(45 + i * 90); R = Matrix.Rotation(a, 4, "Y")
        claw = hc.tube([(0, .004, .029), (0, -.012, .033), (0, -.030, .035), (0, -.043, .030), (0, -.048, .021)], .0031, "brushed_steel", 8, 3, radii=[1, 1, 1, .9, .7, .25])
        hinge = hc.box((.011, .009, .007), (0, .003, .0295), mat="dark_steel", bevel=.0014)
        coil = spring(.0026, .0018, 4, .0006, (0, -.001, .0345), (90, 0, 0), "dark_steel")
        pin = cyl(.0022, .014, (0, .003, .0300), (0, 90, 0), "brushed_steel", .0005, 12)
        for o in (claw, hinge, coil, pin): o.data.transform(R); b.append(o)
    return root("impact_cap", b)


def bypass_module():
    """Small box with two sprung contacts and a selector. Mount face at origin, outward is -Y, contacts toward local -X."""
    b = [hc.box((.056, .006, .030), (0, -.003, 0), mat="dark_steel", bevel=.0016)]
    b.append(hc.box((.052, .024, .036), (0, -.018, 0), mat="dark_enamel", bevel=.0055, segments=2))
    b.append(hc.box((.046, .002, .030), (0, -.0308, 0), mat="gun_steel", bevel=.0008))
    b.append(screws([(x, -.0318, z) for x in (-.019, .019) for z in (-.011, .011)], (0, -1, 0), .0025))
    b.append(_y(.0092, -.031, -.036, "gun_steel", .001, 24, .007))
    b.append(_y(.0072, -.036, -.040, "plastic_black", .0012, 24, .007))
    b.append(hc.box((.0028, .004, .016), (.007, -.0418, 0), (0, 35, 0), "sign_paint", .0008))
    for i, mat in enumerate(("lamp_amber", "plastic_black")): b.append(_y(.0028, -.031, -.0338, mat, .0008, 12, -.011, .006 - i * .012))
    for z in (.008, -.008):
        b.append(hc.cyl(.0052, .010, (-.030, -.018, z), (0, 90, 0), "ceramic", .001, 16))
        b.append(spring(.0036, .0026, 4, .0008, (-.046, -.018, z), (0, 90, 0)))
        b.append(hc.cyl(.0022, .016, (-.043, -.018, z), (0, 90, 0), "brass", .0006, 10))
        b.append(hc.sphere(.0034, (-.0512, -.018, z), mat="brass", rings=6))
    b.append(hc.tube([(.026, -.020, -.008), (.036, -.020, -.010), (.036, -.008, -.014), (.022, -.004, -.014)], .0026, "cable_black", 10, 6))
    b.append(hc.box((.028, .0012, .004), (.002, -.0322, -.0125), mat="yellow_paint", bevel=.0004))
    return root("bypass_module", b)


def insulated_grip():
    """Ribbed ceramic-white split collar round the cutter grip; origin at its rear face, extends forward 0.085."""
    inner = .0236
    b = [_turn([(.002, inner), (.002, .027), (.083, .027), (.083, inner)], "ceramic", 24)]
    for i in range(6):
        f = .009 + i * .012
        b.append(_turn([(f, .0268), (f + .0018, .0305), (f + .0068, .0305), (f + .0086, .0268)], "ceramic", 24))
    for f0, f1 in ((0, .007), (.081, .088)):
        b.append(_turn([(f0, .0225), (f0 + .001, .0292), (f1 - .001, .0292), (f1, .0225)], "gun_steel", 24))
    for f in (.0035, .0845):
        b.append(hc.box((.012, .0062, .008), (0, -f, -.0312), mat="gun_steel", bevel=.0012)); b.append(screw((.006, -f, -.0312), (1, 0, 0), .0026))
    b.append(hc.box((.0016, .074, .004), (.0303, -.044, 0), mat="yellow_paint", bevel=.0005))
    return root("insulated_grip", b)


WEAPONS = {"bolt_driver": bolt_driver, "flare_pistol": flare_pistol, "arc_cutter": arc_cutter}
MODS = {"locking_head": locking_head, "return_spool": return_spool, "long_burn_sleeve": long_burn_sleeve, "impact_cap": impact_cap,
        "bypass_module": bypass_module, "insulated_grip": insulated_grip}
FITS = {"bolt_driver": {"mod_a": "locking_head", "mod_b": "return_spool"}, "flare_pistol": {"mod_a": "long_burn_sleeve", "mod_b": "impact_cap"},
        "arc_cutter": {"mod_a": "bypass_module", "mod_b": "insulated_grip"}}
# ---------------------------------------------------------------- previews
# First-person cameras fitted by reprojection to the references: eye, target, horizontal fov, roll (degrees).
FP = {
    "bolt_driver": ((.332, .5561, .2451), (.2408, .0653, .2171), 65.1, -10.1),
    "flare_pistol": ((.5503, .7944, .1483), (.414, .3141, .1758), 63.6, 3.0),
    "arc_cutter": ((.7192, 1.5632, .1102), (.5366, 1.0978, .1176), 26.6, 1.0),
}
# the part of reference 02 that shows each weapon: (pixel rectangle, the Side that maps it)
REF02 = {"bolt_driver": ((150, 150, 970, 390), BD), "flare_pistol": ((150, 395, 380, 535), FL), "arc_cutter": ((400, 385, 970, 525), AC)}


def bounds(root_obj):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in hc.family(root_obj) if o.type == "MESH" for c in o.bound_box]
    return Vector((min(p[i] for p in pts) for i in range(3))), Vector((max(p[i] for p in pts) for i in range(3)))


def sheet(name, root_obj, shots, size, columns=2, dark=False, floor=False):
    """Contact sheet where each shot (eye, target, fov, matrix applied to the model for that shot) may turn the model."""
    import numpy as np
    tiles = []; home = root_obj.matrix_world.copy(); tmp = name.replace("/", "_") + "_tile"
    for eye, at, fov, M in shots:
        root_obj.matrix_world = M @ home if M else home; bpy.context.view_layer.update()
        hc.preview(tmp, root_obj, camera=[(eye, at, fov)], size=size, dark=dark, floor=floor)
        path = os.path.join(hc.PREVIEWS, tmp + ".png"); im = bpy.data.images.load(path); a = np.zeros(size[0] * size[1] * 4, np.float32); im.pixels.foreach_get(a)
        tiles.append(a.reshape(size[1], size[0], 4)); bpy.data.images.remove(im); os.remove(path)
    root_obj.matrix_world = home; bpy.context.view_layer.update()
    cols = min(columns, len(tiles)); rows = -(-len(tiles) // cols); out = np.zeros((rows * size[1], cols * size[0], 4), np.float32); out[..., 3] = 1
    for i, t in enumerate(tiles): y = (rows - 1 - i // cols) * size[1]; x = (i % cols) * size[0]; out[y:y + size[1], x:x + size[0]] = t
    im = bpy.data.images.new("sheet_out", cols * size[0], rows * size[1]); im.pixels.foreach_set(out.ravel()); im.filepath_raw = os.path.join(hc.PREVIEWS, name.replace("/", "_") + ".png"); im.file_format = "PNG"; im.save(); bpy.data.images.remove(im)
    print("SHEET", name, flush=True)


def fitted_distance(width, fov): return width / 2 / math.tan(math.radians(fov) / 2)


def side_shot(name):
    """The camera that frames exactly the reference 02 crop, so the two can be laid over each other."""
    (x0, y0, x1, y1), S = REF02[name]
    at = Vector((0, S.y((x0 + x1) / 2), S.z((y0 + y1) / 2))); w = (x1 - x0) * S.s; d = fitted_distance(w, 8)
    return (tuple(at + Vector((d * S.flip, 0, 0))), tuple(at), 8, None), (836, round(836 * (y1 - y0) / (x1 - x0)))


def fp_shot(name):
    eye, at, fov, roll = FP[name]; e = Vector(eye); f = (Vector(at) - e).normalized()
    M = Matrix.Translation(e) @ Matrix.Rotation(math.radians(roll), 4, f) @ Matrix.Translation(-e)
    return (eye, at, fov, M)


def digits(name, r):
    """Stand-in for what the game draws live on the display, for previews only."""
    bpy.context.view_layer.update(); s = next(o for o in r.children if o.name.startswith("socket_display")); M = s.matrix_world.copy(); parts = []
    if name == "bolt_driver":
        parts = [hc.text("06", .0145, (-.009, -.001, 0), mat="lamp_amber"), hc.text("18", .0085, (.015, -.001, -.002), mat="lamp_amber")]
    elif name == "arc_cutter":
        parts = [hc.box((.0062, .001, .013), ((i - 2) * .0095, -.001, 0), mat="lamp_amber", bevel=0) for i in range(5)]
    for p in parts:
        p.data.transform(M); hc.parent(p, r)
    return parts


def review(name, r):
    digits(name, r)
    lo, hi = bounds(r); c = (lo + hi) / 2; L = max(hi.y - lo.y, (hi.z - lo.z) * 1.78); d = fitted_distance(L * 1.12, 12)
    side, size = side_shot(name)
    turn = Matrix.Translation(c) @ Matrix.Rotation(math.radians(-90), 4, "Z") @ Matrix.Translation(-c)
    sheet("weapons/" + name + "_side", r, [side], (1672, size[1] * 2))
    sheet("weapons/" + name + "_fp", r, [fp_shot(name)], (1672, 941), dark=True)
    sheet("weapons/" + name, r, [
        (tuple(c + Vector((d, 0, 0))), tuple(c), 12, None),
        (tuple(c + Vector((0, .0001 * d, d))), tuple(c), 12, turn),
        (tuple(c + Vector((0, -1, .06)) * (L / 2 + fitted_distance(max(hi.x - lo.x, (hi.z - lo.z) * 1.78) * 1.2, 8))), tuple(c), 8, None),
        (tuple(c + Vector((-d, 0, 0))), tuple(c), 12, None),
        (tuple(c + Vector((.55, .75, .38)) * L * 1.5), tuple(c), 40, None),
        (tuple(c + Vector((-.6, -.75, .32)) * L * 1.5), tuple(c), 40, None)], (836, 470))


def main():
    want = [a for a in hc.ARGS if not a.startswith("--")]
    for table, folder in ((WEAPONS, "weapons"), (MODS, "mods")):
        for name, fn in table.items():
            full = folder + "/" + name
            if want and not any(full.startswith(w) for w in want): continue
            hc.reset(); r = fn()
            if "--no-export" not in hc.ARGS: hc.export(full, r)
            if "--preview" not in hc.ARGS: continue
            if folder == "weapons": review(name, r)
            else: hc.preview(full, r, views=("three", "side", "front", "top"), size=(600, 450), floor=False, dark=False)


if __name__ == "__main__":
    main()
