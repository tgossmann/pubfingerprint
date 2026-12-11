#!/usr/bin/env python3
"""Compare two or more publication records built the same way from ORCID (Fig 2 of the article).

usage: python3 two_records.py OUTPREFIX "Label=file_from_orcid.csv=Name as on papers" ["Label=file.csv=Name" ...]

Each CSV is the *_from_orcid.csv that `pubfingerprint.py --orcid <iD>` writes. Papers are classified by the
OpenAlex field of their primary topic (column line_openalex_field), so all records are classified alike.
A name may be given in several spellings separated by '|', e.g. "Gossmann=g.csv=Gossmann, T|Goßmann, T".

Panel a: field of each paper in order of publication. Panels b, c: effective numbers (Hill number q = 1)
of research fields and of co-authors in random subsets of 5 papers up to the size of the smallest record
(200 subsets per size); lines show the mean, bands the 95% interval. Records are drawn in the order
given; neither direction is better.

Writes OUTPREFIX.png and OUTPREFIX.pdf. Show other people's records only with their consent.
"""
import contextlib, io, sys
import matplotlib.pyplot as plt
import pubfingerprint as pf

FIELD_SHORT = {"Biochemistry, Genetics and Molecular Biology": "Genetics & molecular biology",
               "Physics and Astronomy": "Physics",
               "Agricultural and Biological Sciences": "Agricultural & biological sciences"}
OKABE_ITO = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"]
OTHER = "#BBBBBB"
LINESTYLES = ["-", "--", ":", "-."]


def load(spec):
    label, fn, names = spec.split("=", 2)
    with contextlib.redirect_stdout(io.StringIO()):
        papers = pf.read(fn)
        for p in papers:
            p["line"] = FIELD_SHORT.get(p["extra"].get("line_openalex_field", ""), p["extra"].get("line_openalex_field", "")) or "Unclassified"
        return label, pf.Record(papers, names.split("|"))


def main(out, specs, n_fields=4, reps=200):
    recs = dict(load(s) for s in specs)
    order = list(recs)
    # the most common fields over all records get colours; the rest are pooled for display only
    counts = {}
    for r in recs.values():
        for p in r.papers:
            counts[p["line"]] = counts.get(p["line"], 0) + 1
    top = [f for f, _ in sorted(counts.items(), key=lambda x: -x[1]) if f != "Unclassified"][:n_fields]
    colour = {f: OKABE_ITO[i] for i, f in enumerate(top)}
    colour["Other fields"] = OTHER
    label = {nm: f"{nm} ({len(r.papers)} papers, {r.papers[0]['year']}–{r.papers[-1]['year']})" for nm, r in recs.items()}

    smallest = min(len(r.papers) for r in recs.values())
    sizes = sorted(set(list(range(5, smallest, 4)) + [smallest]))
    rare = {nm: {d: r.rarefy(d, sizes, reps=reps) for d in ["Research lines", "Co-authors"]} for nm, r in recs.items()}

    plt.rcParams.update({"font.size": 8, "axes.labelsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
                         "legend.fontsize": 7, "axes.spines.top": False, "axes.spines.right": False,
                         "savefig.dpi": 400, "savefig.bbox": "tight", "pdf.fonttype": 42})
    n = len(order)
    fig = plt.figure(figsize=(7.2, 2.9 + 0.75 * n))
    gs = fig.add_gridspec(n + 1, 2, height_ratios=[0.5] * n + [1.6], hspace=1.0, wspace=0.3)
    for i, nm in enumerate(order):
        ax = fig.add_subplot(gs[i, :]); papers = recs[nm].papers; N = len(papers)
        for k, p in enumerate(papers):
            ax.add_patch(plt.Rectangle((k, 0), 0.9, 1, color=colour.get(p["line"], OTHER), lw=0))
        ax.set_xlim(-0.3, N); ax.set_ylim(0, 1); ax.set_yticks([])
        yrs = [p["year"] for p in papers]; span = yrs[-1] - yrs[0]
        step = 10 if span > 30 else 5 if span > 15 else 2
        ticks = []
        for target in range((yrs[0] // step) * step, yrs[-1] + 1, step):
            k = next((k for k, y in enumerate(yrs) if y >= target), None)
            if k is not None and (not ticks or k - ticks[-1] >= 5):
                ticks.append(k)
        ax.set_xticks([k + 0.45 for k in ticks]); ax.set_xticklabels([str(yrs[k]) for k in ticks])
        ax.spines["left"].set_visible(False)
        ax.set_title(label[nm], loc="left", fontsize=8, pad=3)
        if i == 0:
            ax.text(-0.06, 1.3, "a", transform=ax.transAxes, fontweight="bold", fontsize=9)
            handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in colour.values()]
            ax.legend(handles, list(colour), ncol=len(colour), loc="lower left", bbox_to_anchor=(0.12, 1.5),
                      frameon=False, handlelength=1, columnspacing=1.2)
        if i == n - 1:
            ax.set_xlabel("Papers in order of publication, coloured by research field (year of the paper below)")
    for j, (dim, ylab) in enumerate([("Research lines", "Effective research fields"), ("Co-authors", "Effective co-authors")]):
        ax = fig.add_subplot(gs[n, j])
        for nm, ls in zip(order, LINESTYLES):
            rr = rare[nm][dim]; x = [e["papers"] for e in rr]
            ax.plot(x, [e["q1"] for e in rr], ls=ls, color="#333333", lw=1.4, label=nm)
            ax.fill_between(x, [e["q1_lo"] for e in rr], [e["q1_hi"] for e in rr], color="#333333", alpha=0.12, lw=0)
        if dim == "Co-authors":
            ax.set_yscale("log"); ax.set_yticks([3, 10, 30, 100, 300]); ax.set_yticklabels(["3", "10", "30", "100", "300"])
            ax.minorticks_off()
        ax.set_xlabel("Number of papers (random subsets)"); ax.set_ylabel(ylab); ax.margins(x=0.03)
        ax.text(-0.18, 1.02, "bc"[j], transform=ax.transAxes, fontweight="bold", fontsize=9)
        if j == 0:
            ax.legend(loc="lower right", frameon=False)
    fig.savefig(out + ".png"); fig.savefig(out + ".pdf")
    plt.close(fig)
    for nm, r in recs.items():
        t = r.temporal()
        print(f"{nm}: {len(r.papers)} papers; switches between fields {t['switches']} "
              f"(random order 95%: {t['random_order_95']}); at {smallest} papers: "
              + ", ".join(f"{d} {rare[nm][d][-1]['q1']:.1f}" for d in rare[nm]))
    print("wrote", out + ".png", "and", out + ".pdf")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2:])
