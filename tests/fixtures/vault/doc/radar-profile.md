# Radar profile

What the research radar looks for. You own this file; the radar only reads it (from `research-radar`, every morning). Edit the YAML block below; prose outside it is ignored by the code.

Seeded 2026-12-01 from the project notes and `60 Methods/` (reasoning, not from a source). Plan: `doc/decisions/2026-12-01-research-radar-plan.md`.

How the parts are used:
- `topics`: each `query` is sent to Europe PMC (journals and bioRxiv/medRxiv preprints), restricted to items first published since the last run. `keywords` score the results (title and abstract); `project` is shown in the digest as the reason.
- `citation_watch`: every DOI in `60 Methods/` is watched for new citing papers (Semantic Scholar). Methods with a `priority_tags` tag, or in a `priority_families` family, go to the top section of the digest.
- `authors`: Semantic Scholar author IDs to follow (empty for now; decision 5).
- `cfp_feeds`, `position_feeds`, `seminar_feeds`: RSS or iCal URLs. Job boards mostly offer email alerts; RSS feeds of saved searches can be added here when a site offers one.
- `limits`: how much reaches the digest and the vault.

```yaml
topics:
  - name: Variants in single-cell and spatial data
    project: "Project - WREN"
    query: '("single-cell" OR "single-nucleus" OR "spatial transcriptomics" OR Visium OR "Slide-seq" OR "Stereo-seq") AND ("somatic mutation" OR "germline variant" OR genotyping OR "allele-specific" OR SNV OR "clonal")'
    keywords: [genotype, variant, mutation, allele, snv, somatic, germline, clone, visium, spatial, single-nucleus, wgs]
  - name: Gene regulatory network inference
    project: "Project - Master thesis"
    query: '("gene regulatory network" OR regulon OR "GRN inference") AND ("single-cell" OR multiome OR scATAC OR "multi-omics")'
    keywords: [regulatory network, grn, transcription factor, enhancer, regulon, chromatin, multiome, atac]
  - name: Multi-omics integration
    project: "Project - Master thesis"
    query: '("multi-omics integration" OR "multiomics integration" OR "multi-omic integration") AND (benchmark OR robustness OR regulation OR "factor analysis")'
    keywords: [multi-omics, multiomics, integration, benchmark, robustness, factor, proteomics, metabolomics]
  - name: Melanoma multi-omics
    project: "Project - Melanoma multi-omics"
    query: 'melanoma AND (proteomics OR "multi-omics" OR "spatial transcriptomics" OR "single-cell" OR lipidomics)'
    keywords: [melanoma, braf, nras, immunotherapy, proteomics, spatial, single-cell]
  - name: Liver spatial atlases
    project: "Project - WREN"
    query: 'liver AND ("spatial transcriptomics" OR "cell atlas" OR Visium)'
    keywords: [liver, hepatocyte, masld, nafld, zonation, visium, atlas]
  - name: Maternal immune activation and lipids
    project: "Project - LPJ lipidomics (MIA)"
    query: '"maternal immune activation" AND (lipidomics OR metabolomics OR lipid)'
    keywords: [maternal immune activation, mia, lipid, lipidomics, brain, offspring]
  - name: Network biology with prior knowledge
    project: "Project - Network biology (CORNETO)"
    query: '("prior knowledge" OR "causal network" OR "signaling network") AND (omics) AND (optimization OR "network inference" OR "integer programming")'
    keywords: [network, prior knowledge, causal, signaling, optimization, footprint]

citation_watch:
  methods_folder: "60 Methods"
  priority_tags: [wren-competitor]
  priority_families: ["Single-cell variant evidence", "Spatial variant evidence", "Joint genotype-transcriptome assays"]

authors: []   # Semantic Scholar author IDs, e.g. "1234567"; decision 5: none yet

positions:
  kinds: [phd, research assistant, postdoc, industry]   # order = priority
  keywords: [bioinformatics, computational biology, systems biology, single-cell, spatial transcriptomics, multi-omics, genomics, machine learning]
  locations: []          # empty = anywhere
  start_from: "2027-09"  # defence 21-25 June 2027 (source: [[Project - Master thesis]])

cfp_feeds:
  - http://www.wikicfp.com/cfp/rss?cat=bioinformatics
  - http://www.wikicfp.com/cfp/rss?cat=computational%20biology
  - http://www.wikicfp.com/cfp/rss?cat=systems%20biology
position_feeds: []   # RSS of saved job searches (EURAXESS, academics.de, Nature Careers, jobs.ac.uk) when offered
seminar_feeds: []    # iCal (.ics) URLs of talk series

limits:
  digest_papers: 15          # papers listed per daily digest (after the competitor watch)
  promote_per_week: 20       # decision 3
  deadline_horizon_days: 56  # deadlines shown in the digest
  min_score: 2.0             # items below this stay in the database only
```
