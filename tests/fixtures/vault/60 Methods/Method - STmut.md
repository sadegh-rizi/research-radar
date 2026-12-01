---
type: method
family: Spatial variant evidence
status: unread
year: 2023
first_author: "Chen"
title: "STmut: a framework for visualizing somatic alterations in spatial transcriptomics data of cancer"
venue: "Genome Biology"
doi: "10.1186/s13059-023-03121-6"
url: https://doi.org/10.1186/s13059-023-03121-6
preprint: false
id_verified: "PMC article page PMC10688493 (Genome Biology 24:273), 2026-11-28; not re-checked on Crossref"
omics: "Visium spatial transcriptomics reads + matched tumour DNA (exome) for point mutations and allelic imbalance"
applies_to_bulk: "no (spatial)"
tags:
  - method
  - variant-evidence
  - spatial
  - wren-competitor
---

# STmut

## Main idea
Framework that maps somatic point mutations (mutant vs reference reads per spot), allelic imbalance at germline heterozygous SNPs and arm-level copy number onto Visium tissue sections of cancers.

> Summary written 2026-11-28 from a web-tool extraction of the PMC full text (PMC10688493), not a human read. Set `status: read` once checked.

## Primary reference
Chen 2023, *STmut: a framework for visualizing somatic alterations in spatial transcriptomics data of cancer*, Genome Biology. https://doi.org/10.1186/s13059-023-03121-6

## Omics integrated
Visium (fresh-frozen and FFPE) reads; matched exome of the same tumour for point mutations and allelic imbalance; copy number needs no DNA (source: PMC10688493).

## Strengths
- Uses matched DNA to define the mutations, then reads the alleles in spots: DNA-anchored for somatic variants (source: PMC10688493).
- Three alteration types on one tissue (source: PMC10688493).

## Limitations and doubts
- Point mutations and allelic analyses only on fresh-frozen Visium; FFPE chemistry does not permit SNV analysis (source: PMC10688493).
- Sensitivity limited by 3′-biased coverage over the mutant base; allelic imbalance detectable mainly in highly expressed genes (source: PMC10688493).
- Scripts (samtools mpileup, CNVkit-RNA, R), not an interactive app; maps made in Loupe Browser (source: PMC10688493).
- Somatic and tumour only; no germline cohort, no single-cell layer (reasoning).

## Relation to my work
- Closest spatial competitor of WREN for somatic variants; datasets include six melanoma lymph-node metastases from Pozniak et al. (fresh-frozen, no matched DNA) and one FFPE melanoma (source: PMC10688493). See [[Dataset - Pozniak melanoma Visium]].
- Applies to bulk cohorts (CPTAC-SKCM, LPJ): no (spatial)

## Related
- Family: [[Methods index#Spatial variant evidence]]
- Project: [[Project - WREN]]
