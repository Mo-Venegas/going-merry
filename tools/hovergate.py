"""Put every :hover rule behind @media (hover:hover), so on a phone a tapped thing doesn't stay lit (2026-12-01, from the
Ops Console review: "hover effects behind @media (hover: hover)"). Rules whose selector list mixes hover and non-hover parts
are split: the plain parts stay where they are, the hover parts move into a media block right after, so the cascade order
is unchanged. Rules already inside a (hover:hover) block, and @keyframes / @font-face / @property, are left alone.

    python3 tools/hovergate.py static/app.css static/links.css themes/deck.css      # rewrites them; prints counts
    python3 tools/hovergate.py --check static/app.css …                             # exit 1 if an ungated :hover is left
"""
import re, sys

def scan(css, i):
    """From css[i] (just after a '{'), return the index of the matching '}', skipping strings and comments."""
    depth = 1
    while i < len(css):
        c = css[i]
        if css.startswith("/*", i):
            i = css.index("*/", i) + 2; continue
        if c in "\"'":
            j = i + 1
            while css[j] != c:
                j += 2 if css[j] == "\\" else 1
            i = j + 1; continue
        if c == "{": depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0: return i
        i += 1
    raise ValueError("unbalanced braces")

def split_sel(sel):
    """Split a selector list on top-level commas (not inside :is(), :not(), [attr=", "])."""
    out, depth, cur, q = [], 0, "", ""
    for c in sel:
        if q:
            cur += c
            if c == q: q = ""
            continue
        if c in "\"'": q = c
        elif c in "([": depth += 1
        elif c in ")]": depth -= 1
        if c == "," and depth == 0:
            out.append(cur); cur = ""
        else:
            cur += c
    out.append(cur)
    return [x.strip() for x in out if x.strip()]

def gate(css, inside_hover=False, stats=None):
    stats = stats if stats is not None else {"moved": 0, "split": 0}
    out, i = [], 0
    while i < len(css):
        if css.startswith("/*", i):
            j = css.index("*/", i) + 2; out.append(css[i:j]); i = j; continue
        if css[i].isspace():
            out.append(css[i]); i += 1; continue
        b = css.find("{", i)
        semi = css.find(";", i)
        if b == -1:
            out.append(css[i:]); break
        if css[i] == "@" and semi != -1 and semi < b:          # @import, @charset …
            out.append(css[i:semi + 1]); i = semi + 1; continue
        head = css[i:b]
        end = scan(css, b + 1)
        body = css[b + 1:end]
        h = head.strip()
        if h.startswith("@"):
            if re.match(r"@(media|container|supports|layer)\b", h):
                hov = inside_hover or bool(re.search(r"hover\s*:\s*hover", h))
                out.append(head + "{" + gate(body, hov, stats) + "}")
            else:
                out.append(head + "{" + body + "}")
        elif ":hover" in h and not inside_hover:
            parts = split_sel(h)
            hov = [p for p in parts if ":hover" in p]
            rest = [p for p in parts if ":hover" not in p]
            lead = head[:len(head) - len(head.lstrip())]
            if rest:
                out.append(lead + ",".join(rest) + "{" + body + "}")
                stats["split"] += 1
            out.append(("" if rest else lead) + "@media (hover:hover){" + ",".join(hov) + "{" + body + "}}")
            stats["moved"] += 1
        else:
            out.append(head + "{" + body + "}")
        i = end + 1
    return "".join(out)

def ungated(css, inside=False):
    """Count :hover rules not inside a (hover:hover) block."""
    n, i = 0, 0
    while i < len(css):
        if css.startswith("/*", i):
            i = css.index("*/", i) + 2; continue
        b = css.find("{", i)
        if b == -1: break
        semi = css.find(";", i)
        if css[i:].lstrip().startswith("@") and semi != -1 and semi < b:
            i = semi + 1; continue
        head = re.sub(r"/\*.*?\*/", "", css[i:b], flags=re.S).strip(); end = scan(css, b + 1)
        if head.startswith("@media") or head.startswith("@container") or head.startswith("@supports"):
            n += ungated(css[b + 1:end], inside or bool(re.search(r"hover\s*:\s*hover", head)))
        elif ":hover" in head and not inside and not head.startswith("@"):
            n += 1
        i = end + 1
    return n

if __name__ == "__main__":
    check = "--check" in sys.argv
    bad = 0
    for f in [a for a in sys.argv[1:] if not a.startswith("--")]:
        css = open(f).read()
        if check:
            n = ungated(css); bad += n; print(f"{f}: {n} ungated :hover rule(s)")
            continue
        st = {"moved": 0, "split": 0}
        new = gate(css, False, st)
        if new != css:
            open(f, "w").write(new)
        print(f"{f}: {st['moved']} hover rule(s) gated, {st['split']} selector list(s) split")
    sys.exit(1 if bad else 0)
