"""Give every Export All button zone the same size without new overlaps.

Desktop layouts only (phone layouts are left as they are).
  * Target zone: 46px tall (40px button + 3px each side) and at least 248px
    wide (240px button + 4px each side).
  * Taller zones shrink to 46px around their centre.
  * Shorter zones grow into free space above/below, keeping a 2px gap from
    anything visible. Helper sheets 5px tall or less are ignored (they are
    invisible), and so is anything the zone already overlapped by design.
  * If there is still not enough room, the neighbouring floating worksheet
    (150px or taller) is trimmed by up to 12px on the side facing the button.
  * Narrow zones widen to the right, else to the left, under the same rules.
  * Tiled (non-floating) zones are not moved; they are reported instead.

Usage: python3 layout_buttons.py IN.twb OUT.twb [report.json]
"""
import json
import sys
from lxml import etree

T_H, T_W, GAP, SLIVER, MAX_TRIM, BIG = 46, 248, 2, 5, 12, 150


def in_device(z):
    return any(a.tag == "devicelayout" for a in z.iterancestors())


def hidden(z):
    return z.get("hidden-by-user") == "true" or any(
        a.get("hidden-by-user") == "true" for a in z.iterancestors() if a.tag == "zone")


def R(z):
    return [int(float(z.get(k))) for k in ("x", "y", "w", "h")]


def hits(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def process_dashboard(d, report):
    s, zs = d.find("size"), d.find("zones")
    if s is None or zs is None or not s.get("maxheight"):
        return
    DH, DW = int(s.get("maxheight")), int(s.get("maxwidth"))
    hu, wu = 100000 / DH, 100000 / DW
    leaves = [z for z in zs.iter("zone") if z.find("zone") is None and not in_device(z)
              and not hidden(z) and z.get("type-v2") != "empty"]
    exports = [z for z in leaves if "exportall" in (z.get("param") or "")]

    for z in exports:
        x, y, w, h = R(z)
        orig = (x, y, w, h)
        rec = dict(dashboard=d.get("name"), zone=z.get("id"),
                   before=f"{round(w / wu)}x{round(h / hu)}px")
        if z.getparent() is not zs:
            rec["result"] = "tiled zone: left as is"
            report.append(rec)
            continue
        pre = [o for o in leaves if o is not z and hits(R(o), orig)]
        blockers = [o for o in leaves if o is not z and o not in pre
                    and R(o)[3] / hu > SLIVER]
        gap = GAP * hu

        def free_v(x, w, y, h):
            up, dn = y, 100000 - (y + h)
            near_up = near_dn = None
            for o in blockers:
                ox, oy, ow, oh = R(o)
                if ox + ow <= x or ox >= x + w:
                    continue
                if oy >= y + h and oy - (y + h) < dn:
                    dn, near_dn = oy - (y + h), o
                elif oy + oh <= y and y - (oy + oh) < up:
                    up, near_up = y - (oy + oh), o
            return up, dn, near_up, near_dn

        notes = []
        # ---- width first (so the vertical check uses the final width)
        tw = round(T_W * wu)
        if w < tw:
            need = tw - w
            for nx in (x, x - need, x - need // 2):
                cand = (nx, y, tw, h)
                if nx >= 0 and nx + tw <= 100000 and not any(
                        hits(R(o), cand) for o in blockers):
                    x, w = nx, tw
                    break
            else:
                notes.append("could not widen (no free space beside it)")

        # ---- height
        th = round(T_H * hu)
        if h > th:
            y, h = y + (h - th) // 2, th
        elif h < th:
            need = th - h
            up, dn, n_up, n_dn = free_v(x, w, y, h)
            up, dn = max(0, up - gap), max(0, dn - gap)
            short = need - min(up + dn, need)
            # trim a big floating worksheet next to the button if needed
            for side, nb in (("dn", n_dn), ("up", n_up)):
                if short <= 0 or nb is None:
                    continue
                ox, oy, ow, oh = R(nb)
                floating = nb.getparent() is zs
                big_sheet = (nb.get("type-v2") is None and nb.get("name")
                             and floating and oh / hu >= BIG)
                limit = round(MAX_TRIM * hu)
                if nb.get("type-v2") == "text" and floating:
                    # text box: only trim spare space below its last line
                    runs = [r.text or "" for r in nb.iter("run")]
                    lines = sum(r.count("\n") for r in runs) + 1
                    size = max([int(r.get("fontsize")) for r in nb.iter("run")
                                if r.get("fontsize")] or [12])
                    need_px = lines * size * 1.5 + 16
                    spare = oh / hu - need_px
                    if spare <= 0:
                        continue
                    limit = round(min(spare, 20) * hu)
                elif not big_sheet:
                    continue
                t = min(short, limit)
                if side == "dn":
                    nb.set("y", str(int(oy + t))); nb.set("h", str(int(oh - t)))
                else:
                    nb.set("h", str(int(oh - t)))
                short -= t
                notes.append(f"trimmed '{nb.get('name')}' by {round(t / hu)}px")
            # re-measure after any trimming, keeping the 2px gap
            up, dn, _, _ = free_v(x, w, y, h)
            up, dn = max(0, int(up - gap) - 1), max(0, int(dn - gap) - 1)
            take_dn = min(dn, need // 2 + need % 2)
            take_up = min(up, need - take_dn)
            take_dn = min(dn, need - take_up)
            y, h = y - take_up, h + take_up + take_dn
            if h < th:
                notes.append(f"only {round(h / hu)}px of height available")
        # keep the zone inside the dashboard
        if y + h > 100000:
            y = 100000 - h
        if x + w > 100000:
            x = 100000 - w
        x, y = max(0, x), max(0, y)
        if any(hits(R(o), (x, y, w, h)) for o in blockers):
            x, y, w, h = orig
            notes.append("kept original size (no room without overlapping)")
        z.set("x", str(int(x))); z.set("y", str(int(y)))
        z.set("w", str(int(w))); z.set("h", str(int(h)))
        rec["after"] = f"{round(w / wu)}x{round(h / hu)}px"
        rec["result"] = "; ".join(notes) or "ok"
        report.append(rec)


def main(src, dst, rep=None):
    tree = etree.parse(src)
    report = []
    for d in list(tree.getroot().iter("dashboard")):
        if d.find("zones") is not None:
            process_dashboard(d, report)
    tree.write(dst, xml_declaration=True, encoding="utf-8")
    if rep:
        json.dump(report, open(rep, "w"), ensure_ascii=False, indent=1)
    ok = sum(r["result"] == "ok" for r in report)
    print(f"{ok}/{len(report)} zones at the standard size")
    for r in report:
        if r["result"] != "ok":
            print("  ", r)


if __name__ == "__main__":
    main(*sys.argv[1:4])
