# Demo run

Captured on 2026-12-09 against the live Reactome service.

## search_pathways("TP53")

- `R-HSA-5633007` Regulation of TP53 Activity
- `R-HSA-6804754` Regulation of TP53 Expression
- `R-HSA-6804757` Regulation of TP53 Degradation
- `R-HSA-3700989` Transcriptional Regulation by TP53
- `R-HSA-9723907` Loss of Function of TP53 in Cancer

## get_pathway("R-HSA-69620")

- name: Cell Cycle Checkpoints
- species: Homo sapiens
- released: 2005-01-24, updated: 2017-06-22
- summary: A hallmark of the human cell cycle in normal somatic cells is its precision. This remarkable fidelity is achieved by a number of signal transduction pathways, known as checkpoints, which monitor cell cycle progression en...

## list_participants("R-HSA-69620", limit=5)

- participants: 114, unique: 114, references: 279
- SCF-BTrCP1,2 [nucleoplasm] (DefinedSet)
- p-S82-CDC25A [nucleoplasm] (DefinedSet)
- Ub [nucleoplasm] (DefinedSet)
- PolyUb-p-S82-CDC25A [nucleoplasm] (DefinedSet)
- CSNK1A1,CSNK1E [nucleoplasm] (DefinedSet)

## enrich_pathways(["TP53", "EGFR", "BRCA1"])

- pathways found: 233, identifiers not found: 0

- `R-HSA-6796648` TP53 Regulates Transcription of DNA Repair Genes p=5.37e-08 fdr=1.4e-05
- `R-HSA-212436` Generic Transcription Pathway p=5.82e-07 fdr=7.57e-05
- `R-HSA-73857` RNA Polymerase II Transcription p=9.05e-07 fdr=7.78e-05
- `R-HSA-3700989` Transcriptional Regulation by TP53 p=1.26e-06 fdr=8.18e-05
- `R-HSA-6804754` Regulation of TP53 Expression p=1.69e-06 fdr=8.79e-05

## pathway_stats("R-HSA-69620")

- genes: 272
- immediate child pathways: 3
- `R-HSA-69615` G1/S DNA Damage Checkpoints
- `R-HSA-69481` G2/M Checkpoints
- `R-HSA-69618` Mitotic Spindle Checkpoint

The original 2026-12-09 capture reported 17 child pathways because it counted
every Pathway returned by `containedEvents`, which includes descendants at all
depths. The direct children come from `hasEvent` in `/data/query/enhanced/{id}`.
