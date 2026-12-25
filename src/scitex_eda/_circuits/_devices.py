"""Device records shared by the topologies. Widths are per finger, in um; bulk is vss or vdd."""


def m(name, t, d, g, s, w, l, nf):
    return dict(name=name, t=t, d=d, g=g, s=s, w=round(w, 3), l=round(l, 3), nf=int(nf))


def inv(tag, a, y, nfn, nfp, l, wn=1.6, wp=3.2):
    return [
        m(f"n{tag}", "n", y, a, "vss", wn, l, nfn),
        m(f"p{tag}", "p", y, a, "vdd", wp, l, nfp),
    ]
