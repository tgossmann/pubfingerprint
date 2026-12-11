"""
web_adapter.py: builds the paper list for pubfingerprint from data fetched by a web browser.

The web version (docs/index.html) runs pubfingerprint in the browser with Pyodide. Browsers
cannot use urllib, so the page fetches the public ORCID record and the matching OpenAlex works
with JavaScript and passes the JSON here. The rules are the same as in the command-line ORCID
mode: works with a DOI only, published versions preferred over preprints, preprints without a
published version and corrections/errata left out, group authors not counted as people.
Author lists come from OpenAlex (the command line uses Crossref), so values can differ slightly.
"""
import re
import publication_map as pm


def orcid_entries(works_json):
    """One entry per ORCID work group: (title, year, [DOIs, published ones first])."""
    out = []
    for g in (works_json or {}).get("group", []):
        dois, title, year = [], "", None
        for ws in g.get("work-summary", []) or []:
            title = title or (((ws.get("title") or {}).get("title") or {}).get("value") or "")
            year = year or (((ws.get("publication-date") or {}).get("year") or {}).get("value"))
            for eid in ((ws.get("external-ids") or {}).get("external-id") or []):
                if (eid.get("external-id-type") or "").lower() == "doi":
                    d = (eid.get("external-id-value") or "").strip().lower()
                    d = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", d)
                    if d and d not in dois:
                        dois.append(d)
        dois.sort(key=lambda d: pm._is_preprint(d))
        out.append((title, year, dois))
    return out


def orcid_dois(works_json, found=None):
    """(title, [DOIs]) per ORCID work, plus one entry per DOI found by title (found: {doi: title})."""
    out = [(t, d) for t, _, d in orcid_entries(works_json)]
    return out + [(t, [d]) for d, t in (found or {}).items()]


def all_dois(works_json, found=None):
    """Every DOI to look up in OpenAlex (the page fetches them in batches of 50)."""
    return sorted({d for _, ds in orcid_dois(works_json, found) for d in ds})


def lookup_plan(works_json, person_json, mailto=""):
    """Works without a DOI: which are copies of listed works, and which to look up in Crossref by title.
    Returns dict(copies=[titles], queries=[dict(title, year, url)], family=...)."""
    family = person_names(person_json)[2]
    copies, look_up = pm.sort_no_doi(orcid_entries(works_json))
    queries = [dict(title=t, year=y, url=pm.crossref_title_query(t, family, mailto)) for t, y in look_up
               if family and len(pm.norm_title(t).split()) >= 3]
    short = [t for t, y in look_up if not (family and len(pm.norm_title(t).split()) >= 3)]
    return dict(copies=copies, queries=queries, too_short=short, family=family)


def accept_matches(plan, answers):
    """answers: Crossref 'items' lists, one per query in plan['queries'] (None if the request failed).
    Returns (found {doi: orcid title}, details, still without a DOI)."""
    found, details, missing = {}, [], list(plan.get("too_short") or [])
    for q, items in zip(plan["queries"], answers):
        hit = pm.pick_crossref_match(items, q["title"], q["year"], plan["family"]) if items is not None else None
        if hit:
            found[hit["doi"]] = q["title"]; details.append(dict(orcid_title=q["title"], **hit))
        else:
            missing.append(q["title"])
    return found, details, missing


def person_names(person_json):
    nm = (person_json or {}).get("name") or {}
    given = ((nm.get("given-names") or {}).get("value") or "").strip()
    family = ((nm.get("family-name") or {}).get("value") or "").strip()
    credit = ((nm.get("credit-name") or {}).get("value") or "").strip()
    variants = [x for x in [f"{given} {family}".strip(), credit] if x]
    for o in (((person_json or {}).get("other-names") or {}).get("other-name") or []):
        if (o.get("content") or "").strip():
            variants.append(o["content"].strip())
    return credit or f"{given} {family}".strip(), list(dict.fromkeys(variants)), family


def _doi(w):
    return re.sub(r"^https?://doi\.org/", "", (w.get("doi") or "")).lower()


def build_papers(orcid, person_json, works_json, openalex_works, include_preprints=False,
                 found=None, lookup=None, author_works=None):
    """Return (papers, me, display_name, report) for pubfingerprint.run().
    found: {doi: ORCID title} for DOIs found by title; lookup: dict(copies, details, missing) from the
    title look-up; author_works: works OpenAlex attributes to this ORCID iD (for the completeness check)."""
    display, variants, family = person_names(person_json)
    # OpenAlex merges a preprint (or an older DOI) into the current record and returns it under the current DOI;
    # the page then looks such DOIs up one by one and marks each answer with _queried_doi
    oa, merged = {}, {}
    for w in openalex_works or []:
        if not w.get("doi"):
            continue
        oa[_doi(w)] = w
        q = (w.get("_queried_doi") or "").lower()
        if q and q != _doi(w):
            merged[q] = w
    oid = orcid.strip().replace("https://orcid.org/", "")
    found, lookup = found or {}, lookup or {}
    papers, report = [], dict(groups=0, kept=0, no_doi=list(lookup.get("missing") or []), not_in_openalex=[], preprints=[],
                              corrections=[], copies=list(lookup.get("copies") or []),
                              found_by_title=list(lookup.get("details") or []), duplicates=[], journal_version=[])
    names = []
    for title, dois in orcid_dois(works_json, found):
        if not dois:
            continue          # works without a DOI are counted by the title look-up (copies, found, missing)
        report["groups"] += 1
        hits = [w for w in (oa.get(d) or merged.get(d) for d in dois) if w is not None]
        w = next((w for w in hits if not _is_pre(w, _doi(w))), None)
        if w is None:
            pre = next(iter(hits), None)
            if pre is None:
                report["not_in_openalex"].append(title or dois[0]); continue
            if not include_preprints:
                report["preprints"].append(title or dois[0]); continue
            w = pre
        ttl = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", w.get("title") or title or "")).strip()
        if pm.NOT_A_PAPER.match(ttl):
            report["corrections"].append(ttl); continue
        authors, corr, countries, own_inst = [], [], set(), ""
        for a in w.get("authorships") or []:
            nm = (a.get("raw_author_name") or (a.get("author") or {}).get("display_name") or "").strip()
            if not nm or pm.ORG_NAME.search(nm):
                continue
            authors.append(nm)
            if a.get("is_corresponding"):
                corr.append(nm)
            countries.update(a.get("countries") or [])
            countries.update(i.get("country_code") for i in (a.get("institutions") or []) if i.get("country_code"))
            if ((a.get("author") or {}).get("orcid") or "").endswith(oid):
                names.append(nm)
                inst = [i.get("display_name") for i in (a.get("institutions") or []) if i.get("display_name")]
                own_inst = own_inst or (inst[0] if inst else "")
        if not authors or not w.get("publication_year"):
            report["not_in_openalex"].append(ttl); continue
        pt = w.get("primary_topic") or {}
        extra = {}
        if pt:
            extra["line_openalex_topic"] = pt.get("display_name") or "Unclassified"
            for lv in ("subfield", "field", "domain"):
                extra[f"line_openalex_{lv}"] = (pt.get(lv) or {}).get("display_name") or "Unclassified"
        src = ((w.get("primary_location") or {}).get("source") or {})
        if any(d in found for d in dois):
            extra["doi_source"] = "found by title (Crossref)"
        via = None if _doi(w) in dois else next((d for d in dois if merged.get(d) is w), None)
        papers.append(dict(_via=via, _orcid_title=title, id=None, year=int(w["publication_year"]), title=ttl, journal=src.get("display_name") or "",
                           line=extra.get("line_openalex_subfield", "Unclassified"), authors=authors,
                           doi=_doi(w), type=w.get("type", ""), countries=sorted(countries), corresponding=corr,
                           equal_first=[], approaches=[], own_institution=own_inst, extra=extra))
    # the same work can appear in two ORCID groups (for example a preprint whose journal version is listed too);
    # entries that carry the work's own DOI are kept first, the others are reported as duplicates
    papers.sort(key=lambda p: p["_via"] is not None)
    seen, uniq = set(), []
    for p in papers:
        k = re.sub(r"[^a-z]", "", p["title"].lower())[:80]
        if p["doi"] in seen or k in seen:
            report["duplicates"].append(p["_orcid_title"] or p["title"]); continue
        seen.update([p["doi"], k]); uniq.append(p)
        if p["_via"]:
            report["journal_version"].append(dict(orcid_title=p["_orcid_title"] or p["title"], preprint_doi=p["_via"], doi=p["doi"]))
    for p in papers:
        p.pop("_via", None); p.pop("_orcid_title", None)
    report["kept"] = len(uniq)
    entries = orcid_entries(works_json)
    report["not_in_orcid"] = pm.not_in_orcid(author_works, [e[0] for e in entries] + list(found.values()),
                                             [d for e in entries for d in e[2]] + list(found))
    report["orcid_entries"] = len(entries)
    me, found = pm.find_me(uniq, variants + list(dict.fromkeys(names)), family)
    report["recognised"] = found
    return uniq, me, display, report


def _is_pre(w, doi):
    return (w.get("type") or "") == "preprint" or pm._is_preprint(doi)
