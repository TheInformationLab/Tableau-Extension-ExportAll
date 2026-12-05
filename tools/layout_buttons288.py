"""Place every Export All button with one size and even spacing.

Desktop layouts only (phone layouts are left as they are).

Size     : every button zone becomes exactly BTN_W x BTN_H px (the button
           fills it), left edge kept where the designer put it.
Spacing  : at least GAP px between the button and any visual (sheet, text,
           image, filter...) or divider line (thin dark 'empty' zone).
           The button is centred vertically in the free band it sits in.
Making room (only when the band is too small, in this order):
           1. trim a neighbouring floating worksheet >= 150px tall,
           2. trim spare space under the last line of a floating text box,
           3. nudge a neighbouring floating divider line into its own
              free space (keeping GAP on its other side),
           never more than MAX_TAKE px from any one object.
Tiled buttons (inside layout containers) are widened to BTN_W by taking
width from the empty filler beside them; their height is set by the
container, so it is left alone.
Invisible helper sheets (<= 5px) are ignored.

Usage: python3 layout_buttons.py IN.twb OUT.twb [report.json]
"""
import json
import sys
from lxml import etree

BTN_W, BTN_H, GAP, SLIVER, MAX_TAKE, BIG = 288, 48, 8, 5, 16, 150


def in_device(z):
    return any(a.tag == "devicelayout" for a in z.iterancestors())


def hidden(z):
    return z.get("hidden-by-user") == "true" or any(
        a.get("hidden-by-user") == "true" for a in z.iterancestors() if a.tag == "zone")


def R(z):
    return [float(z.get(k)) for k in ("x", "y", "w", "h")]


def setR(z, x, y, w, h):
    for k, v in zip("xywh", (x, y, w, h)):
        z.set(k, str(int(round(v))))


def style(z):
    st = z.find("zone-style")
    return {f.get("attr"): f.get("value") for f in st.findall("format")} if st is not None else {}


def is_export(z):
    return "exportall" in (z.get("param") or "")


def classify(z, DH, DW):
    """'divider', 'visual' or None (ignored)."""
    if z.find("zone") is not None or in_device(z) or hidden(z) or is_export(z):
        return None
    hp, wp = float(z.get("h")) * DH / 1e5, float(z.get("w")) * DW / 1e5
    if z.get("type-v2") == "empty":
        bg = (style(z).get("background-color") or "").lower()
        if bg not in ("", "#ffffff", "#fff", "transparent") and (hp <= 6 or wp <= 6):
            return "divider"
        return None
    if hp <= SLIVER or wp <= SLIVER:
        return None
    return "visual"


def text_spare_px(z, DH):
    runs = [r.text or "" for r in z.iter("run")]
    lines = sum(r.count("\n") for r in runs) + 1
    size = max([int(r.get("fontsize")) for r in z.iter("run") if r.get("fontsize")] or [12])
    return float(z.get("h")) * DH / 1e5 - (lines * size * 1.5 + 16)


def process_dashboard(d, report):
    s, zs = d.find("size"), d.find("zones")
    if s is None or zs is None or not s.get("maxheight"):
        return
    DH, DW = int(s.get("maxheight")), int(s.get("maxwidth"))
    hu, wu = 1e5 / DH, 1e5 / DW
    things = [(o, k) for o in zs.iter("zone") for k in [classify(o, DH, DW)] if k]
    buttons = [z for z in zs.iter("zone") if is_export(z) and not in_device(z) and not hidden(z)]
    placed = []  # rectangles of buttons already placed (they block each other)

    for z in buttons:
        x, y, w, h = R(z)
        rec = dict(dashboard=d.get("name"), zone=z.get("id"),
                   before=f"{round(w / wu)}x{round(h / hu)}px")
        tw, th = BTN_W * wu, BTN_H * hu

        # ---- tiled button: widen via its filler sibling, height is the container's
        if z.getparent() is not zs:
            par = z.getparent()
            sib = [c for c in par if c.tag == "zone" and c is not z and c.get("type-v2") == "empty"]
            cur = float(z.get("fixed-size") or w / wu)
            need = BTN_W - cur
            if need > 0 and sib:
                f = sib[0]
                if f.get("fixed-size"):
                    f.set("fixed-size", str(int(float(f.get("fixed-size")) - need)))
                f.set("w", str(int(float(f.get("w")) - need * wu)))
                z.set("fixed-size", str(BTN_W))
                z.set("w", str(int(BTN_W * wu)))
                rec["result"] = f"tiled: widened to {BTN_W}px using the empty filler"
            # give the row the same 8px above and below the 40px button
            if par.get("fixed-size") and par.get("param") == "horz":
                row = BTN_H + 2 * GAP
                if float(par.get("fixed-size")) < row:
                    par.set("fixed-size", str(row))
                    for c in [par] + [c for c in par if c.tag == "zone"]:
                        c.set("h", str(int(row * hu)))
                    rec["result"] += f"; row height set to {row}px"
            else:
                rec["result"] = "tiled: left as is"
            report.append(rec)
            continue

        # ---- floating button
        x = min(max(0, x), 1e5 - tw)
        others = [(o, k) for o, k in things]
        gap_u = GAP * hu

        def blockers_in_column(x0, x1):
            out = []
            for o, k in others:
                ox, oy, ow, oh = R(o)
                if ox < x1 + GAP * wu and x0 - GAP * wu < ox + ow:
                    out.append((o, k))
            for pr in placed:
                if pr[0] < x1 and x0 < pr[0] + pr[2]:
                    out.append((pr, "button"))
            return out

        col = blockers_in_column(x, x + tw)
        cy = y + h / 2

        def band(col):
            top, bot, a, b = 0.0, 1e5, None, None
            for o, k in col:
                oy, oh = (o[1], o[3]) if k == "button" else R(o)[1:4:2]
                if oy + oh <= cy and oy + oh > top:
                    top, a = oy + oh, (o, k)
                elif oy >= cy and oy < bot:
                    bot, b = oy, (o, k)
            return top, bot, a, b

        # anything whose box contains the button centre was overlapped by
        # design (e.g. button drawn over a table's empty header strip):
        # treat its nearest edge as the limit rather than giving up
        def hits(a, b):
            e = 1.0 * hu  # touching edges are not an overlap
            return (a[0] < b[0] + b[2] - e and b[0] < a[0] + a[2] - e
                    and a[1] < b[1] + b[3] - e and b[1] < a[1] + a[3] - e)
        orig = (x, y, w, h)
        inside = [(o, k) for o, k in col if k not in ("button", "divider")
                  and (R(o)[1] < cy < R(o)[1] + R(o)[3] or hits(R(o), orig))]
        notes = []
        if inside:
            o, k = inside[0]
            notes.append("sits over " + ", ".join(repr(o.get('name') or o.get('type-v2')) for o, _ in inside) + " (as designed)")
            col = [c for c in col if c not in inside]

        top, bot, above, below = band(col)
        need = th + 2 * gap_u - (bot - top)

        def take(item, side, amount):
            if item is None or amount <= 0:
                return 0
            o, k = item
            if k == "button" or o.getparent() is not zs:
                return 0
            ox, oy, ow, oh = R(o)
            lim = MAX_TAKE * hu
            if k == "divider":
                # move the line away from the button into its own free space
                if side == "below":
                    nxt = min([R(p)[1] for p, kk in others if p is not o and R(p)[1] >= oy + oh
                               and R(p)[0] < ox + ow and ox < R(p)[0] + R(p)[2]] or [1e5])
                    room = nxt - (oy + oh) - gap_u
                else:
                    prv = max([R(p)[1] + R(p)[3] for p, kk in others if p is not o
                               and R(p)[1] + R(p)[3] <= oy
                               and R(p)[0] < ox + ow and ox < R(p)[0] + R(p)[2]] or [0])
                    room = oy - prv - gap_u
                t = max(0, min(amount, lim, room))
                if t:
                    nr = (ox, oy + t if side == "below" else oy - t, ow, oh)
                    if any(hits(R(p), nr) for p, kk in others if p is not o and not hits(R(p), (ox, oy, ow, oh))):
                        return 0
                    setR(o, *nr)
                    notes.append(f"moved a divider line {round(t / hu)}px")
                return t
            if o.get("type-v2") == "text":
                lim = min(lim, max(0, text_spare_px(o, DH)) * hu)
                icons = [R(p) for p, kk in others if p.get("type-v2") == "bitmap"
                         and R(p)[1] >= oy and R(p)[1] < oy + oh
                         and R(p)[0] < ox + ow and ox < R(p)[0] + R(p)[2]]
                if icons:
                    lowest = max(r[1] + r[3] for r in icons)
                    lim = min(lim, max(0, (oy + oh) - lowest - 4 * hu))
            elif not (o.get("type-v2") is None and o.get("name") and oh / hu >= BIG):
                return 0
            elif oh / hu >= 300:
                lim = 24 * hu  # tall charts can spare a little more
            t = max(0, min(amount, lim))
            if t:
                if side == "below":
                    setR(o, ox, oy + t, ow, oh - t)
                else:
                    setR(o, ox, oy, ow, oh - t)
                notes.append(f"trimmed '{o.get('name') or 'text box'}' {round(t / hu)}px")
            return t

        for _ in range(4):
            top, bot, above, below = band(col)
            need = th + 2 * gap_u - (bot - top)
            if need <= 0:
                break
            got = take(below, "below", need / 2)
            got += take(above, "above", need - got)
            if got < need:
                got += take(below, "below", need - got)
            if got <= 0:
                break
        top, bot, above, below = band(col)

        # still too tight on the left: try the same strip at the right edge
        if (bot - top) < th + 2 * gap_u and not inside:
            rx = 1e5 - x - tw  # mirror the left margin
            rcol = blockers_in_column(rx, rx + tw)
            rinside = [c for c in rcol if c[1] not in ("button", "divider") and hits(R(c[0]), (rx, y, tw, h))]
            rcol = [c for c in rcol if c not in rinside]
            t0, b0 = 0.0, 1e5
            for o, k in rcol:
                oy, oh = (o[1], o[3]) if k == "button" else R(o)[1:4:2]
                if oy + oh <= cy + 40 * hu and oy + oh > t0 and oy < cy:
                    t0 = oy + oh
                elif oy >= cy - 40 * hu and oy < b0 and oy + oh > cy:
                    b0 = oy
            if not rinside and (b0 - t0) >= th + 2 * gap_u and abs((t0 + b0) / 2 - cy) < 60 * hu:
                x, col, top, bot = rx, rcol, t0, b0
                cy = (t0 + b0) / 2
                notes.append("moved to the right edge of the same strip (no room on the left)")

        # stay close to where the designer placed the button
        win = 18 * hu
        if inside:
            # drawn over something on purpose: keep its centre, only normalise size
            top = max(top, cy - th / 2 - win)
            bot = min(bot, cy + th / 2 + win)
        else:
            top = max(top, y - win - gap_u)
            bot = min(bot, y + h + win + gap_u)
        avail = bot - top
        if avail >= th:
            ny = top + (avail - th) / 2
            pass
        else:
            ny = cy - th / 2
            notes.append("not enough room for 40px without touching a neighbour; kept centre")
        ny = min(max(0, ny), 1e5 - th)
        newly = [o for o, k in others if hits(R(o), (x, ny, tw, th)) and not hits(R(o), orig)]
        if newly:
            # fall back to the original spot, normalised to 40px around its centre
            ny = min(max(0, cy - th / 2), 1e5 - th)
            notes.append("kept original position (moving would overlap " +
                         repr(newly[0].get('name') or newly[0].get('type-v2')) + ")")
        setR(z, x, ny, tw, th)
        placed.append((x, ny, tw, th))
        rec["after"] = f"{BTN_W}x{BTN_H}px"
        t2, b2, _, _ = band(col)
        rec["gap_px"] = round(min(ny - t2, b2 - (ny + th)) / hu, 1)
        rec["moved_px"] = round(((ny + th / 2) - cy) / hu)
        if rec["gap_px"] < GAP - 0.5:
            notes.append(f"gap only {rec['gap_px']:.0f}px")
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
    ok = sum(r.get("gap_px", 0) >= GAP - 0.5 or r["result"].startswith("tiled") for r in report)
    print(f"{ok}/{len(report)} buttons with >= {GAP}px spacing")
    for r in report:
        if not (r.get("gap_px", 0) >= GAP - 0.5 or r["result"].startswith("tiled")):
            print("  ", r)


if __name__ == "__main__":
    main(*sys.argv[1:4])
