"""Put each Export All button in its proper place in the Item hierarchy.

These dashboards keep floating items bottom-to-top in the XML, which
Tableau shows top-to-bottom in the Layout pane's Item hierarchy (last in
the XML = first in the list). Each button is moved so it comes right
after the visual it belongs to (the nearest visual directly above it) and
before the content below it.

Safety: a button is never placed underneath another visible item that
overlaps it (that item would block clicks); in that case it is put just in
front of the overlapping item instead, and the case is reported.

Tab order is unaffected: the dashboards use Tableau's automatic
top-to-bottom, left-to-right focus order (enable-sort-zone-taborder).

Usage: python3 order_buttons.py IN.twb OUT.twb
"""
import sys
from lxml import etree
sys.path.insert(0, __import__("os").path.dirname(__file__))
from layout_buttons import classify, R, is_export, in_device, hidden  # noqa: E402


def overlap(a, b, tol):
    return (a[0] < b[0] + b[2] - tol and b[0] < a[0] + a[2] - tol
            and a[1] < b[1] + b[3] - tol and b[1] < a[1] + a[3] - tol)


def process(d, report):
    s, zs = d.find("size"), d.find("zones")
    if s is None or zs is None or not s.get("maxheight"):
        return
    DH, DW = int(s.get("maxheight")), int(s.get("maxwidth"))
    tol = 1e5 / DH
    kids = [z for z in zs if z.tag == "zone"]
    floating = kids[1:]
    buttons = [z for z in floating if is_export(z) and not in_device(z) and not hidden(z)]
    visuals = [z for z in zs.iter("zone") if classify(z, DH, DW) == "visual"]

    for b in buttons:
        bx, by, bw, bh = R(b)
        above = [v for v in visuals if R(v)[1] + R(v)[3] <= by + tol
                 and R(v)[0] < bx + bw and bx < R(v)[0] + R(v)[2]]
        if not above:
            report.append((d.get("name"), b.get("id"), "no visual above; left in place"))
            continue
        anchor = max(above, key=lambda v: R(v)[1] + R(v)[3])
        # top-level floating element that holds the anchor
        top = anchor
        while top.getparent() is not zs:
            top = top.getparent()
        zs.remove(b)
        order = [z for z in zs if z.tag == "zone"]
        if top is order[0]:
            # anchor is in the tiled layout: slot the button among the floating
            # items by its vertical position (they are stored bottom-to-top)
            idx = len(order)
            for i, z in enumerate(order[1:], start=1):
                if R(z)[1] < by:
                    idx = i
                    break
        else:
            idx = order.index(top)  # just before the anchor (= right after it in the hierarchy)
        # never sit underneath something that overlaps the button
        blockers = [i for i, z in enumerate(order) if i >= idx and z is not top
                    and classify(z, DH, DW) == "visual" and overlap(R(z), R(b), tol)]
        note = f"after '{anchor.get('name') or anchor.get('type-v2')}'"
        if blockers:
            idx = max(blockers) + 1
            note += " (moved in front of an overlapping item)"
        # insert into the real child list at the position of order[idx]
        children = list(zs)
        if idx < len(order):
            zs.insert(children.index(order[idx]), b)
        else:
            zs.append(b)
        report.append((d.get("name"), b.get("id"), note))


def main(src, dst):
    t = etree.parse(src)
    report = []
    for d in list(t.getroot().iter("dashboard")):
        process(d, report)
    t.write(dst, xml_declaration=True, encoding="utf-8")
    flagged = [r for r in report if "overlapping" in r[2] or "no visual" in r[2]]
    print(f"{len(report)} buttons placed; {len(flagged)} special cases")
    for r in flagged:
        print("  ", r)


if __name__ == "__main__":
    main(*sys.argv[1:3])
