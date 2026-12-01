"""Regenerates the "On deck" scene art in deck.css: the cloud field and the ship's rail options.
Run: python3 themes/deck-scene.py   (rewrites the text between the /*scene:...*/ markers)."""
import math, os, random, re, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); CSS = os.path.join(HERE, "deck.css")
def uri(svg): return 'url("data:image/svg+xml,' + urllib.parse.quote(svg, safe=" =:/',.-()") + '")'

# ---- clouds: one wide field over the whole sky, so the gaps between sections show cloud, not only the corners
def cloud(r, cx, cy, w, h, top, under):
    els = []
    n = max(6, int(w / 60))
    for i in range(n):
        t = i / (n - 1); x = cx - w/2 + w*t + r.uniform(-w*.04, w*.04)
        hump = max(0.2, 1 - abs(t - r.uniform(.35, .6)) * 1.7)
        ry = h * (.22 + .5*hump) * r.uniform(.8, 1.15); rx = ry * r.uniform(1.6, 2.6)
        els.append(f"<ellipse cx='{x:.0f}' cy='{cy - ry*.45:.0f}' rx='{rx:.0f}' ry='{ry:.0f}' fill='#dce6ec' fill-opacity='{top:.2f}'/>")
    els.append(f"<ellipse cx='{cx:.0f}' cy='{cy + h*.18:.0f}' rx='{w*.55:.0f}' ry='{h*.32:.0f}' fill='#15293d' fill-opacity='{under:.2f}'/>")
    return "".join(els)
def cloud_field():
    r = random.Random(7); W, H = 1600, 640
    banks = [  # (x, y, width, height, top, under): spread so every gutter and edge crosses some cloud
        (110, 70, 420, 70, .30, .30), (520, 120, 620, 90, .34, .34), (1050, 60, 520, 70, .28, .28), (1480, 140, 460, 80, .32, .30),
        (300, 270, 560, 80, .26, .30), (820, 330, 720, 100, .30, .34), (1350, 300, 520, 80, .26, .28),
        (80, 450, 380, 60, .22, .26), (600, 500, 520, 70, .22, .26), (1200, 470, 600, 70, .22, .26), (1560, 520, 300, 50, .2, .24)]
    body = "".join(cloud(r, *b) for b in banks)
    return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' viewBox='0 0 {W} {H}' preserveAspectRatio='none'>"
            "<defs><filter id='b' x='-10%' y='-30%' width='120%' height='160%'><feGaussianBlur stdDeviation='14'/></filter></defs>"
            f"<g filter='url(#b)'>{body}</g></svg>")

# ---- the rail: you're leaning on it, so it's one long piece of wood across the bottom, no posts
def grain(r, W, y0, y1, n, color, op, width=.9):
    out = []
    for _ in range(n):
        y = r.uniform(y0, y1); a = r.uniform(.4, 1.6); k = r.choice((1, 2, 3)); ph = r.uniform(0, 6.28)
        pts = " ".join(f"{x},{y + a*math.sin(2*math.pi*k*x/W + ph):.2f}" for x in range(0, W + 1, 12))
        out.append(f"<polyline points='{pts}' fill='none' stroke='{color}' stroke-opacity='{op}' stroke-width='{width}'/>")
    return "".join(out)
def knot(r, W, y0, y1, color):
    x, y = r.uniform(40, W - 40), r.uniform(y0, y1)
    return (f"<ellipse cx='{x:.0f}' cy='{y:.1f}' rx='9' ry='{(y1-y0)*.12:.1f}' fill='none' stroke='{color}' stroke-opacity='.45'/>"
            f"<ellipse cx='{x:.0f}' cy='{y:.1f}' rx='4' ry='{(y1-y0)*.05:.1f}' fill='{color}' fill-opacity='.35'/>")
def svg(W, H, inner): return f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' viewBox='0 0 {W} {H}'>{inner}</svg>"
def grad(id_, stops, x2=0, y2=1):
    return (f"<linearGradient id='{id_}' x1='0' y1='0' x2='{x2}' y2='{y2}'>" +
            "".join(f"<stop offset='{o}' stop-color='{c}'/>" for o, c in stops) + "</linearGradient>")
W = 480
def rail1():   # Plank: a flat, worn board face
    r = random.Random(1); H = 30
    return H, svg(W, H, "<defs>" + grad("g", [(0, "#8a6847"), (.12, "#735538"), (1, "#4b3524")]) + "</defs>"
        f"<rect width='{W}' height='{H}' fill='url(#g)'/><rect width='{W}' height='1.5' fill='#b48f66'/>"
        + grain(r, W, 4, H - 3, 9, "#3a281a", .45) + knot(r, W, 8, H - 6, "#3a281a")
        + f"<rect x='{W-1}' width='1' height='{H}' fill='#2c1e14' fill-opacity='.6'/>")
def rail2():   # Handrail: rounded, light catching the top
    r = random.Random(2); H = 40
    return H, svg(W, H, "<defs>" + grad("g", [(0, "#5a412c"), (.08, "#a07b55"), (.28, "#8a6745"), (.65, "#5b4130"), (1, "#2f2117")]) + "</defs>"
        f"<rect width='{W}' height='{H}' fill='url(#g)'/>" + grain(r, W, 6, H - 6, 10, "#3a281a", .4)
        + f"<rect y='7' width='{W}' height='1.2' fill='#d1ad83' fill-opacity='.35'/>")
def rail3():   # Lean: you see its top face in front of you, then the edge dropping away
    r = random.Random(3); H = 60; e = 22
    return H, svg(W, H, "<defs>" + grad("t", [(0, "#644831"), (1, "#7f5f41")]) + grad("f", [(0, "#5a412c"), (1, "#2e2016")]) + "</defs>"
        f"<rect width='{W}' height='{e}' fill='url(#f)'/>" + grain(r, W, 3, e - 3, 4, "#24180f", .45)
        + f"<rect y='{e}' width='{W}' height='2' fill='#c9a477'/>"
        f"<rect y='{e+2}' width='{W}' height='{H-e-2}' fill='url(#t)'/>" + grain(r, W, e + 6, H - 2, 11, "#4a3424", .5, 1.1)
        + knot(r, W, e + 12, H - 6, "#4a3424"))
def rail4():   # Varnished: deep wood with a gloss streak and a thin brass inlay
    r = random.Random(4); H = 46
    return H, svg(W, H, "<defs>" + grad("g", [(0, "#7a4a33"), (.1, "#9c6143"), (.5, "#6e4029"), (1, "#3a2016")])
        + grad("s", [(0, "#ffffff"), (1, "#ffffff")]) + "</defs>"
        f"<rect width='{W}' height='{H}' fill='url(#g)'/>" + grain(r, W, 5, H - 8, 10, "#2e170e", .45)
        + f"<rect y='4' width='{W}' height='3' fill='#ffe9d2' fill-opacity='.16'/>"
        f"<rect y='{H-9}' width='{W}' height='2' fill='#e2c27c' fill-opacity='.85'/><rect y='{H-7}' width='{W}' height='1' fill='#5a3a18'/>")
RAILS = [rail1(), rail2(), rail3(), rail4()]
DEFAULT = 2

def build():
    clouds = ("html{--clouds:" + uri(cloud_field()) + "}\n")
    rails = []
    for i, (h, s) in enumerate(RAILS, 1):
        sel = f':root{"" if i == DEFAULT else ""}[data-rail="{i}"]' if i != DEFAULT else ':root,:root[data-rail="%d"]' % i
        rails.append(f"{sel}{{--rail:{uri(s)};--rail-h:{h}px}}")
    return clouds + "\n".join(rails) + "\n"

s = open(CSS).read()
s = re.sub(r"/\*scene:art\*/.*?/\*scene:end\*/", lambda m: "/*scene:art*/\n" + build() + "/*scene:end*/", s, flags=re.S)
open(CSS, "w").write(s)
print("deck.css scene art rebuilt;", len(s), "bytes")
