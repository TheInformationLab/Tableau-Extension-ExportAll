"""Apply the Ontario-accessible style to WageTrends dashboards.

1. Grows each floating Export All zone (desktop layout) into the free space
   above and below it, up to 58px tall, keeping a 2px gap so nothing overlaps.
2. Restyles every navigation (tab) button to match the download button:
     current tab  -> #0066CC fill, white Open Sans bold 16px
     other tabs   -> white fill, 2px #0066CC border, #0066CC Open Sans bold 16px
   (phone layouts keep 14px text because their tab zones are small)

Usage: python3 style_workbook.py IN.twb OUT.twb
"""
import sys
from lxml import etree

BLUE = "#0066cc"
DASH_H = 3100            # all dashboards are fixed 1100 x 3100
UNIT = 100000 / DASH_H   # layout units per pixel
TARGET_PX, GAP_PX = 58, 2


def in_device_layout(z):
    return any(a.tag == "devicelayout" for a in z.iterancestors())


def rect(z):
    return [int(float(z.get(k))) for k in ("x", "y", "w", "h")]


def grow_export_zones(dash):
    zones = dash.find("zones")
    if zones is None:
        return 0
    leaves = [z for z in zones.iter("zone")
              if z.find("zone") is None and not in_device_layout(z)
              and z.get("hidden-by-user") != "true" and z.get("type-v2") != "empty"]
    changed = 0
    for z in leaves:
        if "exportall" not in (z.get("param") or ""):
            continue
        x, y, w, h = rect(z)
        above = below = None
        for o in leaves:
            if o is z:
                continue
            ox, oy, ow, oh = rect(o)
            if ox + ow <= x or ox >= x + w:
                continue
            if oy >= y + h:
                g = oy - (y + h)
                below = g if below is None else min(below, g)
            elif oy + oh <= y:
                g = y - (oy + oh)
                above = g if above is None else min(above, g)
        if below is None:
            # parked at the dashboard's bottom edge (used by phone-only content); leave as is
            continue
        gap = GAP_PX * UNIT
        free_up = max(0, (above if above is not None else 0) - gap)
        free_dn = max(0, below - gap)
        need = max(0, TARGET_PX * UNIT - h)
        if need == 0:
            continue
        take_dn = min(free_dn, need / 2)
        take_up = min(free_up, need - take_dn)
        take_dn = min(free_dn, need - take_up)
        if take_up + take_dn < 1:
            continue
        z.set("y", str(int(y - take_up)))
        z.set("h", str(int(h + take_up + take_dn)))
        changed += 1
    return changed


def style_tabs(root):
    n = 0
    for z in root.iter("zone"):
        b = z.find("button")
        if b is None or b.find("toggle-action") is not None:
            continue
        if not (b.get("action") or "").startswith("tabdoc:goto-sheet"):
            continue
        vs = b.find("button-visual-state")
        font = vs.find("button-caption-font-style")
        fmts = {f.get("attr"): f for f in vs.findall("format")}
        bg = (fmts.get("background-color").get("value").lower()
              if "background-color" in fmts else "#ffffff")
        active = bg not in ("#ffffff", "#fff")
        size = "14" if in_device_layout(z) else "16"

        if font is None:
            font = etree.SubElement(vs, "button-caption-font-style")
        font.attrib.clear()
        font.set("bold", "true")
        font.set("fontcolor", "#ffffff" if active else BLUE)
        font.set("fontname", "Open Sans")
        font.set("fontsize", size)

        for f in vs.findall("format"):
            vs.remove(f)
        def add(attr, val):
            e = etree.SubElement(vs, "format"); e.set("attr", attr); e.set("value", val)
        add("background-color", BLUE if active else "#ffffff")
        add("border-style", "solid")
        add("border-width", "2")
        add("border-color", BLUE)
        n += 1
    return n


def main(src, dst):
    parser = etree.XMLParser(remove_blank_text=False, strip_cdata=False)
    tree = etree.parse(src, parser)
    root = tree.getroot()
    grown = sum(grow_export_zones(d) for d in root.iter("dashboard"))
    tabs = style_tabs(root)
    tree.write(dst, xml_declaration=True, encoding="utf-8")
    print(f"download zones enlarged: {grown}; tab buttons restyled: {tabs}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
