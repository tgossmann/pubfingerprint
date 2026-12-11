# pubfingerprint: describe a publication record without ranking it

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24541213.svg)](https://doi.org/10.5281/zenodo.24541213)

**Web version (no installation):** https://tgossmann.github.io/pubfingerprint/ — enter an ORCID iD and get the profile in your browser.

This software accompanies Gossmann, *Reading scientific careers without ranking them* (2026). From one spreadsheet of your papers, or from your ORCID iD, it produces:

| Output | What it shows |
|---|---|
| `*_profile.pdf` | **The one-file profile sheet (two A4 pages):** key descriptors in words, composition, diversity profile, connection map, rarefaction/accumulation and the research line of each paper over time. It contains no score |
| `*_roles.png/.pdf` | Role in the author list per career period (first, last/corresponding, middle), a byline proxy for the leader / specialized / supporting archetypes of Robinson-Garcia et al. (2020, eLife 9:e60586). A description of how the role changed, not a type assigned to the person |
| `*_fingerprint.png/.pdf` | Compositions that each add up to 100%: own authorship role, team size, credit sharing, recurring vs one-off collaborators, countries per paper, approaches per paper, research lines |
| `*_diversity.png/.pdf/.csv` | Diversity profile: richness and effective numbers (Hill numbers, q = 0, 1, 2) for co-authors (whole and fractional counting), senior/corresponding authors, venues, countries, research lines and approaches |
| `*_rarefaction.png/.pdf` | Expected diversity for random subsets of 5…N papers, and accumulation in chronological order. Use these curves to compare records of different length |
| `*_map.png/.pdf/.svg` | Connection map: papers linked when they share a co-author other than you |
| `*_results.json` | All numbers, including rarefied values, rolling-window profiles and network statistics |

None of these numbers is a score. Higher diversity is a mathematical property of a record, not evidence of greater quality. The numbers describe how a record is composed, they have no universally desirable direction, and they should never be combined into one index. Rarefied values make diversity comparable with respect to the number of papers only, not with respect to career stage, field or opportunity.

## Install

You need Python 3.8 or later and these packages:

```
python3 -m pip install matplotlib networkx numpy
```

## Run it

**From an ORCID iD only (one command, one PDF):**

```
python3 pubfingerprint.py --orcid 0000-0002-1825-0097
```

The script reads the name and all works with a DOI from the public ORCID record, fetches the author lists from Crossref, adds from OpenAlex the countries of all authors' institutions, the corresponding author(s), the person's own institution and a named topic for every paper, recognises the person on each paper (including spelling variants such as "Gossmann"/"Goßmann"), and writes everything to `results/<ORCID iD>/`. The page to look at is **`<ORCID iD>_profile.pdf`**. Adding `--mailto you@uni.edu` is polite to Crossref and makes requests more reliable. Research lines are OpenAlex subfields by default; `--lines topic` (finer), `--lines field` (coarser) or `--lines network` (groups of papers sharing co-authors) change this, and `--no-openalex` skips OpenAlex. Shared first authorship and approaches cannot be retrieved automatically.

**From your own spreadsheet (more dimensions: countries, corresponding authors, approaches, your own research lines):**

```
python3 pubfingerprint.py --csv my_papers.csv --me "Jane A. Doe" --out results/jane
```

If your name appears in different forms on your papers, repeat `--me` for each form. `--name "Jane Doe"` sets the name printed on the profile sheet. A good workflow is to start from ORCID, open the `*_from_orcid.csv` it writes, add the missing columns, and rerun with `--csv`.

## Input CSV

Make one row per paper. Only `year` and `authors` are required; every other column you fill in adds a dimension to the output.

| column | content |
|---|---|
| year | publication year |
| authors | all authors in order, separated by `;` |
| doi | DOI of the paper (needed for `openalex_topics.py`) |
| journal | journal or venue |
| line | your research line or theme. If you leave it empty, groups are detected from shared co-authors |
| countries | affiliation countries of all authors, separated by `;` |
| corresponding | corresponding author(s), separated by `;` |
| equal_first | authors marked as equal-contribution first authors, separated by `;` |
| approaches | approaches used, separated by `;` (e.g. `theory & modelling; population genomics`) |
| own_institution | your own (first-listed) institution on the paper |
| line_coarse, line_fine, … | optional alternative classifications of research lines, used by `robustness.py` |
| title, id | optional |

`examples/template_my_papers.csv` is a minimal example. `examples/example_Gossmann_49plus1.csv` is the full demonstration record from the article.

ORCID mode reads your works and their DOIs, looks up the author lists on Crossref, and writes `*_from_orcid.csv`. ORCID and Crossref do not record countries, corresponding authors, equal contributions or approaches. Add those columns to the CSV and rerun with `--csv` to get the full fingerprint.

## Reproduce the article figures

Figures 1 and 3 (from the author's curated list):

```
python3 pubfingerprint.py --csv examples/example_Gossmann_49plus1.csv --me "Toni I. Gossmann" --out example_output/Gossmann --centre "49 + 1\npapers"
```

Figure 2 (two records built the same way from ORCID; the second record is shown in the article with permission):

```
python3 pubfingerprint.py --orcid 0000-0001-6609-4116 --out results/gossmann
python3 pubfingerprint.py --orcid 0000-0001-9093-2108 --out results/waxman
python3 two_records.py example_output/two_records \
  "T. I. Gossmann=results/gossmann_from_orcid.csv=Gossmann, T|Goßmann, T" \
  "D. Waxman=results/waxman_from_orcid.csv=Waxman, D"
```

ORCID, Crossref and OpenAlex are live sources, so the result can differ slightly from the published figure (records retrieved on 24 November and 10 December 2026). `two_records.py` works for any two or more records; show other people's records only with their consent.

Further analyses from the development of the method (simulated archetypes, robustness, temporal structure):

```
python3 simulate_archetypes.py simulated
python3 compare_records.py example_output/comparison \
  "This record (real)=examples/example_Gossmann_49plus1.csv=Toni I. Gossmann" \
  "Focused theorist (sim.)=simulated/SIMULATED_Focused_theorist.csv=Focal Researcher" \
  "Specialised experimental PI (sim.)=simulated/SIMULATED_Specialised_experimental_PI.csv=Focal Researcher" \
  "Large-consortium member (sim.)=simulated/SIMULATED_Large_consortium_member.csv=Focal Researcher" \
  "Interdisciplinary collaborator (sim.)=simulated/SIMULATED_Interdisciplinary_collaborator.csv=Focal Researcher"
python3 robustness.py examples/example_Gossmann_49plus1.csv "Toni I. Gossmann" example_output/Gossmann line_coarse line line_fine
python3 simulate_temporal.py example_output/temporal examples/example_Gossmann_49plus1.csv "Toni I. Gossmann"

# independent classification (needs internet):
python3 openalex_topics.py examples/example_Gossmann_49plus1.csv examples/example_Gossmann_openalex.csv --mailto you@uni.edu
python3 robustness.py examples/example_Gossmann_openalex.csv "Toni I. Gossmann" example_output/Gossmann_openalex line line_openalex_subfield line_openalex_topic
```

`compare_records.py` also works for real records. Pass one `Label=file.csv=Name` argument per person, with their consent.

## How to read the output

1. Decide your research lines and approach categories before you look at the results.
2. Check whether your results depend on how you classified your research lines: run `robustness.py` with a coarser and a finer classification.
3. Read the compositions, not the totals. Ask what each one describes, not whether it is high.
4. Compare records at an equal number of papers, using the rarefaction curves or the rarefied values in `*_results.json`.
5. A large gap between richness and effective number means that a few categories dominate.
6. A large gap between whole and fractional co-author counts means that a few large-team papers drive your collaborator diversity.
7. Look at the order of your papers, not only the totals: `temporal_lines` in `*_results.json` gives the number of switches between research lines and rolling-window diversity.
8. Compare your own research lines with the groups detected from the network (`publication_map.py` without a `line` column). Where they disagree, look for the people who connect your topics.
9. Never combine the dimensions into one number. Pair the profile with a narrative that explains it.

## Files

- `pubfingerprint.py`: produces the fingerprint, diversity profile, rarefaction and accumulation curves, and connection map
- `publication_map.py`: draws the connection map on its own, and also contains the ORCID/Crossref import
- `simulate_archetypes.py`: simulates the four illustrative 50-paper records. These are simulated data, not real people
- `compare_records.py`: draws diversity profiles and role mixes side by side
- `two_records.py`: compares two or more records built the same way from ORCID (Figure 2 of the article)
- `robustness.py`: tests sensitivity to the resolution of your research-line classification, and runs a permutation null model (1000 shuffles of line labels, group sizes preserved) for how well your lines align with the co-authorship network
- `openalex_topics.py`: adds an independent topic classification from OpenAlex (domain, field, subfield, topic) to your CSV, based on the DOIs. Needs internet access. Then run `robustness.py` with `line_openalex_subfield` and `line_openalex_topic`
- `simulate_temporal.py`: simulates two careers with identical topic diversity, one sequential and one parallel, and shows how the temporal profile tells them apart

Licence: MIT.


## Large records

Records of any length are analysed in full; nothing is truncated. For readability only, figures show the 7 largest research lines by name and pool the rest as "Other (n lines)"; diversity is always computed on all lines. Above 120 papers the connection map shows research lines as nodes (size = papers, bands = shared co-authors between lines) instead of single papers.

## Works without a DOI, and works missing from ORCID

ORCID records often contain entries without a DOI. In the records we tested, about half of them were copies of works already listed with a DOI (typically imported from repository indexes such as BASE), and most of the rest were real papers whose DOI had never been added. Both the web version and the command line therefore:

1. **set aside copies**: an entry without a DOI whose title matches an entry with a DOI (at least 90% of title words in common, same year ±1) is not counted as missing;
2. **look up the DOI by title** in Crossref for the remaining entries: a DOI is used only if the ORCID holder's family name is among the authors, at least 85% of title words agree, and the year agrees within one; titles with fewer than three words are not looked up. Such works are marked `found by title (Crossref)` in the `doi_source` column of the CSV and listed on the web page, so they can be checked and added to ORCID;
3. **report the rest** separately: works for which no DOI could be found, and articles that OpenAlex attributes to the same ORCID iD but that are not on the ORCID record. The latter are shown but never included, because OpenAlex sometimes attributes papers to the wrong person.

Entries listed on ORCID only under a preprint DOI or an older DOI are handled too. The command line follows Crossref's link from a preprint to its published version. The web version asks OpenAlex, which merges such DOIs into the current record; it lists these works on the page with their current DOI, so it can be added to ORCID, and reports a preprint entry next to its listed journal article as a second entry rather than as missing.

**How accurate is the title look-up?** We tested it on two records by hiding the DOIs of all works that have one and looking them up by title (December 2026). Of 165 works, 163 got exactly their own DOI back. One title was too short to look up ("Marmota marmota"), and one 1990 correction was given the DOI of the 1989 paper it corrects, which has the same title. No work got the DOI of an unrelated paper. The test also showed why two details matter: names with ß, umlauts or accents are sent to Crossref in plain letters (Crossref finds "Gossmann" but not "Goßmann"), and a published version is preferred over a preprint with the same title.

## Known limitations of automatically retrieved metadata

- **Completeness:** the profile can only include works on the ORCID record (with a DOI, or whose DOI can be found by title; see above). Check the report and `*_from_orcid.csv` against your own list, and add missing works to ORCID.
- **Author lists:** Crossref sometimes lists consortium members as authors, which inflates co-author counts for consortium papers. Group names ("… Consortium") are removed automatically; individual consortium members are not.
- **Byline roles:** first, last and corresponding position are proxies for contribution; conventions differ between fields (alphabetical order, consortium papers) and corresponding authors are missing for some papers in OpenAlex, which shifts papers into the 'middle author' category.
- **Roles and places:** ORCID and Crossref do not record corresponding authors, countries or institutions; these come from OpenAlex, whose affiliation and corresponding-author data are incomplete for some papers (the script reports for how many it found them). Shared first authorship and approaches are never retrieved automatically.
- **Topics:** OpenAlex assigns one primary topic per paper from its own classification. It describes journals and texts, not the researcher's intentions, and can differ from how researchers would group their own work.
- **Names:** authors are matched on surname plus first initial, so two different people with the same surname and initial are merged, and inconsistent spellings of one person can be split.
- **Ordering:** papers from the same year have no defined order; temporal statistics report how much this matters (`within_year_order_95` in `*_results.json`).

## Repository layout

| Path | Content |
|---|---|
| `*.py` | the tool (`pubfingerprint.py` is the entry point) |
| `examples/` | the demonstration record (50 papers, with DOIs and three classifications), its OpenAlex-classified version, and an empty template |
| `simulated/` | the four simulated records used in the article (invented names) |
| `example_output/` | every output produced by the commands above |
| `six_records/` | Figure 7 of the article: aggregated, anonymised values of six automatically generated profiles and the script that draws them. Per-researcher inputs are not distributed |
| `data/DataS1_publication_dataset.csv` | per-paper dataset of the demonstration record (Data S1). It contains no inferred gender of individual people |

## Citation

If you use this software, please cite the article and the archived release (see `CITATION.cff`).

Author: Toni I. Gossmann, TU Dortmund University, ORCID [0000-0001-6609-4116](https://orcid.org/0000-0001-6609-4116).

## Reporting problems

If a profile looks wrong, the software fails, or works are missing that should be there, please
[open an issue](https://github.com/tgossmann/pubfingerprint/issues), or use the email link at the foot of the
[website](https://tgossmann.github.io/pubfingerprint/). The ORCID iD and a short description help;
please do not send other people's data without their consent.

## Licence

MIT, see `LICENSE`.
