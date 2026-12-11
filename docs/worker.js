// Runs pubfingerprint (Python) in the browser with Pyodide, inside a Web Worker so the page stays responsive.
// Data are fetched from the public ORCID and OpenAlex APIs; nothing is sent anywhere else or stored.
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/";
importScripts(PYODIDE + "pyodide.js");
let py = null, booting = null, busy = false, ready = false;
const say = (msg) => { if (busy) postMessage({ type: "status", msg }); };

// init() is started as soon as the visitor starts typing, so Python usually loads while they enter the iD
function init() {
  if (!booting) booting = boot().catch((e) => { booting = null; throw e; });
  return booting;
}

async function boot() {
  py = await loadPyodide({ indexURL: PYODIDE });
  await py.loadPackage(["numpy", "matplotlib", "networkx"]);
  for (const f of ["publication_map.py", "pubfingerprint.py", "web_adapter.py"]) {
    let r = await fetch("py/" + f + "?v=" + Date.now());
    if (!r.ok) r = await fetch("py/" + f + ".txt?v=" + Date.now());   // hosts that do not serve .py
    if (!r.ok) throw new Error("Could not load " + f);
    py.FS.writeFile(f, await r.text());
  }
  await py.runPythonAsync(`
import os, sys
os.environ["MPLBACKEND"] = "AGG"
import matplotlib; matplotlib.use("Agg")
sys.path.insert(0, ".")
import publication_map as pm, pubfingerprint as pf, web_adapter as wa
# The browser only shows PNGs and offers the one-file PDF, so skip the extra formats and use screen resolution.
# This changes no number: only which files are written and how sharp the PNGs are.
pf.FIG_FORMATS = ("png",); pm.MAP_FORMATS = ("png",); pf.PNG_DPI = pm.PNG_DPI = 150
`);
  ready = true;
  return py;
}

class HttpError extends Error { constructor(status) { super("HTTP " + status); this.status = status; } }

async function getJSON(url, headers = {}) {
  let last = null;
  for (let k = 0; k < 3; k++) {
    try {
      const r = await fetch(url, { headers });
      if (r.ok) return await r.json();
      if (r.status >= 400 && r.status < 500 && r.status !== 429) throw new HttpError(r.status);  // no point retrying
      last = new HttpError(r.status);
    } catch (e) {
      if (e instanceof HttpError && e.status !== 429 && e.status < 500) throw e;
      last = e;
    }
    await new Promise((res) => setTimeout(res, 1500 * (k + 1)));
  }
  throw last instanceof HttpError ? last : new Error("NETWORK");
}

// Plain-language messages for problems with the ORCID record itself
async function getOrcid(url, orcid) {
  try { return await getJSON(url, { Accept: "application/json" }); }
  catch (e) {
    const s = e.status;
    if (s === 404 || s === 400) throw new Error(`There is no ORCID record with the iD ${orcid}. Please check the iD, for example by opening https://orcid.org/${orcid}.`);
    if (s === 409) throw new Error(`The ORCID record ${orcid} is locked or has been deprecated (merged into another iD). Open https://orcid.org/${orcid} to see which iD is current.`);
    if (s === 410) throw new Error(`The ORCID record ${orcid} has been deactivated.`);
    if (s === 429 || s >= 500) throw new Error("ORCID is not responding right now (too many requests or a server problem). Please try again in a few minutes.");
    throw new Error("Could not reach ORCID. Please check your internet connection; some browser extensions and networks block requests to pub.orcid.org.");
  }
}

onmessage = async (ev) => {
  if (ev.data.type === "warm") { init().catch(() => {}); return; }   // preload; errors are reported on the real run
  const { orcid, mailto, includePreprints, demo, phone } = ev.data;
  busy = true;
  try {
    if (!ready) say("Loading Python in your browser (first time: about 30 MB, then cached)…");
    await init();
    const H = { Accept: "application/json" };
    say(demo ? "Loading the example record…" : "Reading the ORCID record…");
    const person = demo ? await getJSON("demo/person.json") : await getOrcid(`https://pub.orcid.org/v3.0/${orcid}/person`, orcid);
    const works = demo ? await getJSON("demo/works.json") : await getOrcid(`https://pub.orcid.org/v3.0/${orcid}/works`, orcid);
    if (!works || !(works.group || []).length)
      throw new Error(`The ORCID record ${orcid} exists but shows no public works. Works must be added to the record and set to "Everyone" (public) to appear here.`);
    py.globals.set("works_json", JSON.stringify(works));
    py.globals.set("person_json", JSON.stringify(person || {}));
    py.globals.set("mailto", mailto || "");
    // Works without a DOI: set aside copies of listed works, then look up the DOI of the rest in Crossref by title
    const plan = JSON.parse(py.runPython("import json; json.dumps(wa.lookup_plan(json.loads(works_json), json.loads(person_json), mailto))"));
    const answers = [];
    for (let i = 0; i < plan.queries.length; i++) {
      say(`Works without a DOI: looking up ${i + 1} of ${plan.queries.length} by title in Crossref…`);
      let items = null;
      if (!demo) {
        try { const j = await getJSON(plan.queries[i].url); items = (j && j.message && j.message.items) || []; } catch (e) { items = null; }
        await new Promise((res) => setTimeout(res, 250));   // be polite to Crossref
      }
      answers.push(items);
    }
    py.globals.set("plan_json", JSON.stringify(plan));
    py.globals.set("answers_json", JSON.stringify(answers));
    py.runPython(`
_found, _details, _missing = wa.accept_matches(json.loads(plan_json), json.loads(answers_json))
lookup = dict(copies=json.loads(plan_json)["copies"], details=_details, missing=_missing)
found = _found
`);
    const dois = py.runPython("json.dumps(wa.all_dois(json.loads(works_json), found))");
    const list = JSON.parse(dois);
    if (!list.length) throw new Error(`The ORCID record ${orcid} lists works, but none of them has a DOI. The profile is built from DOIs, so add them to the works on ORCID and try again.`);
    if (phone && list.length > 150)
      postMessage({ type: "note", msg: `This record has ${list.length} works. On a phone a record this large can take several minutes, and some phones run out of memory; a laptop or desktop is faster.` });
    const oa = demo ? await getJSON("demo/openalex.json") : [];
    const sel = "id,doi,title,publication_year,type,authorships,primary_topic,primary_location";
    let failed = 0;
    for (let i = 0; !demo && i < list.length; i += 50) {
      say(`Fetching details from OpenAlex: ${Math.min(i + 50, list.length)} of ${list.length} DOIs…`);
      const f = encodeURIComponent("doi:" + list.slice(i, i + 50).join("|"));
      const url = `https://api.openalex.org/works?filter=${f}&per-page=50&select=${sel}` + (mailto ? `&mailto=${encodeURIComponent(mailto)}` : "");
      let j = null;
      try { j = await getJSON(url); } catch (e) { failed += 1; continue; }
      if (j && j.results) oa.push(...j.results);
    }
    if (!demo && failed && !oa.length)
      throw new Error("Could not reach OpenAlex, which supplies the author lists. Please try again in a few minutes.");
    // OpenAlex merges a preprint with its journal version and returns that record under the journal DOI, so a batch
    // can leave preprint DOIs unanswered. Those (and any from a failed batch) are looked up one by one.
    if (!demo) {
      const got = new Set(oa.map((w) => String(w.doi || "").toLowerCase().replace(/^https?:\/\/doi\.org\//, "")));
      const missing = list.filter((d) => !got.has(String(d).toLowerCase())).slice(0, 150);
      for (let i = 0; i < missing.length; i++) {
        say(`Checking OpenAlex for DOIs merged into another record (often preprints): ${i + 1} of ${missing.length}…`);
        const f = encodeURIComponent("doi:" + missing[i]);
        try {
          const j = await getJSON(`https://api.openalex.org/works?filter=${f}&per-page=1&select=${sel}` + (mailto ? `&mailto=${encodeURIComponent(mailto)}` : ""));
          const w = j && j.results && j.results[0];
          if (w) { w._queried_doi = String(missing[i]).toLowerCase(); oa.push(w); }
        } catch (e) { /* stays "not found in OpenAlex" */ }
      }
    }
    // Completeness check: articles OpenAlex attributes to this ORCID iD that are not on the ORCID record (shown, not used)
    let authorWorks = [];
    if (!demo) {
      say("Checking OpenAlex for articles missing from the ORCID record…");
      try {
        const m = mailto ? `&mailto=${encodeURIComponent(mailto)}` : "";
        const a = await getJSON(`https://api.openalex.org/authors/orcid:${orcid}` + (mailto ? `?mailto=${encodeURIComponent(mailto)}` : ""));
        let cursor = "*";
        for (let k = 0; a && a.id && cursor && k < 5; k++) {
          const j = await getJSON(`https://api.openalex.org/works?filter=author.id:${a.id.split("/").pop()}&per-page=200&cursor=${cursor}&select=doi,title,publication_year,type${m}`);
          authorWorks.push(...((j && j.results) || []));
          cursor = j && j.results && j.results.length ? j.meta.next_cursor : null;
        }
      } catch (e) { authorWorks = []; }   // the check is optional: the profile does not depend on it
    }
    say("Computing the profile (large records can take a minute or two)…");
    py.globals.set("oa_json", JSON.stringify(oa));
    py.globals.set("author_works_json", JSON.stringify(authorWorks));
    py.globals.set("orcid", orcid);
    py.globals.set("incl", !!includePreprints);
    py.globals.set("say", say);
    const report = await py.runPythonAsync(`
import json, io, contextlib, os
papers, me, display, report = wa.build_papers(orcid, json.loads(person_json), json.loads(works_json), json.loads(oa_json), incl,
                                              found=found, lookup=lookup, author_works=json.loads(author_works_json))
if not papers:
    raise ValueError("None of the ORCID works could be matched to a peer-reviewed article in OpenAlex.")
os.makedirs("/out", exist_ok=True)
for f in os.listdir("/out"):
    os.remove("/out/" + f)
out = "/out/" + orcid
pm.write_csv(papers, out + "_from_orcid.csv")
_steps = [("plot_fingerprint", "Drawing the composition…"), ("plot_diversity", "Computing diversity…"),
          ("plot_rarefaction", "Comparing at equal record size (rarefaction; the slowest step)…"),
          ("plot_roles", "Roles by career period…"), ("plot_sheet", "Writing the one-file PDF profile…")]
for _name, _msg in _steps:
    _f = getattr(pf, "_orig_" + _name, None) or getattr(pf, _name)
    setattr(pf, "_orig_" + _name, _f)
    setattr(pf, _name, (lambda f, m: (lambda *a, **k: (say(m), f(*a, **k))[1]))(_f, _msg))
_draw = getattr(pm, "_orig_draw", None) or pm.draw; pm._orig_draw = _draw
pm.draw = lambda *a, **k: (say("Drawing the connection map…"), _draw(*a, **k))[1]
_dl = getattr(pm, "_orig_draw_lines", None) or pm.draw_lines; pm._orig_draw_lines = _dl
pm.draw_lines = lambda *a, **k: (say("Drawing the connection map…"), _dl(*a, **k))[1]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    rec, res = pf.run(papers, me, out, None, True, name=display, source=f"ORCID {orcid} via OpenAlex")
report["display"] = display
report["me"] = me
report["summary"] = res["summary"]
report["roles"] = [dict(period=r["period"], label=r["label"]) for r in res["roles"]]
report["temporal"] = {k: res["temporal_lines"][k] for k in ("switches", "expected_switches_random", "random_order_95")}
report["diversity"] = {k: dict(richness=v["richness"], q1=v["q1"]) for k, v in res["diversity"].items()}
json.dumps(report)
`);
    const files = {};
    for (const f of py.FS.readdir("/out")) {
      if (f.startsWith(".")) continue;
      files[f] = py.FS.readFile("/out/" + f);
    }
    busy = false;
    postMessage({ type: "done", report: JSON.parse(report), files });
  } catch (e) {
    busy = false;
    postMessage({ type: "error", msg: String(e.message || e).split("\n").filter(Boolean).slice(-1)[0] });
  }
};
