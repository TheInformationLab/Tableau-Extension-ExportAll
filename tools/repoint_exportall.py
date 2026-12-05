"""Repoint every Export All extension in a Tableau workbook (.twb) to a
self-hosted, Ontario-styled build, keeping each button's saved settings
(sheets, columns, file name, label).

Usage:
    python3 repoint_exportall.py IN.twb OUT.twb https://your-host.example.ca/

The URL must be the root of the host where the build/ folder is served
(the extension opens /configure on the same origin).
"""
import re
import sys

OLD_ID = "com.theinformationlab.extensions.exportall"
OLD_URL = "https://exportallextension.theinformationlab.io/exportall.html"
NEW_ID = "ca.on.mlitsd.extensions.exportall"
NEW_VERSION = "2.3.1"


def main(src, dst, new_url):
    if not new_url.startswith("https://"):
        sys.exit("The extension URL must be https://")
    text = open(src, encoding="utf-8").read()
    before = text.count(OLD_URL)

    # zone param: [id].[version].[url]
    text = text.replace(
        f"[{OLD_ID}].[1.0.0].[{OLD_URL}]",
        f"[{NEW_ID}].[{NEW_VERSION}].[{new_url}]",
    )
    # add-in elements
    text = text.replace(
        f"add-in-id='{OLD_ID}' extension-url='{OLD_URL}' extension-version='1.0.0'",
        f"add-in-id='{NEW_ID}' extension-url='{new_url}' extension-version='{NEW_VERSION}'",
    )
    # referenced-extension manifest
    text = text.replace(
        f"<dashboard-extension extension-version='1.0.0' id='{OLD_ID}'>",
        f"<dashboard-extension extension-version='{NEW_VERSION}' id='{NEW_ID}'>",
    )
    text = text.replace(f"<url>{OLD_URL}</url>", f"<url>{new_url}</url>")

    # tidy: trailing spaces inside saved button labels
    text = re.sub(
        r"(<setting key='buttonLabel' value='&quot;)(.*?)\s*(&quot;' />)",
        lambda m: m.group(1) + m.group(2).strip() + m.group(3),
        text,
    )

    left = text.count(OLD_URL) + text.count(OLD_ID)
    if left:
        sys.exit(f"{left} references to the old extension remain; stopping.")
    open(dst, "w", encoding="utf-8").write(text)
    print(f"Repointed {before} references to {new_url}")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
