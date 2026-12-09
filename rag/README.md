# RAG — IRDAI Compliance (Phase 3)

This package retrieves passages from genuine IRDAI regulatory documents and
returns them to the workflow with source references. It is the
**RAG (IRDAI Compliance)** component from `PROJECT_CONTEXT.md` and implements
the input/output shape in `CONTRACTS.md` Section 7.

The component is deliberately **extractive**:

- It never generates legal text, citations, or regulatory requirements.
- It never decides that a claim complies, that fraud occurred, or that a claim
  must be rejected.
- It returns `INSUFFICIENT_EVIDENCE` when nothing relevant is found.
- Generated wording is a fixed template that only describes what was
  retrieved and restates the non-conclusive nature of the result.

No LLM is called in Phase 3, so there is no model that could hallucinate a
regulation.

## Corpus and sources

| Field | Value |
| --- | --- |
| Document | Master Circular on Health Insurance Business |
| Publisher | Insurance Regulatory and Development Authority of India (IRDAI) |
| Reference | `IRDAI/HLT/CIR/PRO/84/5/2024` |
| Date / version | 29.05.2024, Version 1 |
| Local file | `rag/data/irdaihealth.pdf` (30 pages, ~1.5 MB, bilingual) |
| Official listing | <https://irdai.gov.in/web/guest/document-detail?documentId=4942918> |
| Department listing | <https://irdai.gov.in/web/guest/circulars?filterDepartment=HLT&filtersApplied=true> |

The PDF was checked against IRDAI's official listing and its embedded
`IRDAI/HLT/CIR/PRO/84/5/2024` reference before being indexed. Metadata
(title, publisher, reference, date, source URL) is preserved in the manifest
and attached to every retrieved chunk.

Only this one genuine IRDAI document is currently in the corpus. No regulation
was invented, paraphrased into a source, or downloaded from a secondary site
and treated as official.

## Pipeline

```
rag/data/*.pdf|*.txt|*.md
        │
        ▼
documents.py      extract page text (pdfplumber), clean whitespace,
                  drop repeated page footers, preserve page numbers
        │
        ▼
chunking.py       sentence-aware chunks, page-bounded, configurable overlap,
                  best-effort section headings (Chapter/Annexure/A./I.)
        │
        ▼
embeddings.py     TF-IDF vectors (default, offline) or optional
                  sentence-transformer dense vectors
        │
        ▼
vector_store.py   persistent NumPy cosine store (vectors.npy + records.json)
        │
        ▼
retriever.py      top-k similarity search, threshold, near-duplicate removal
        │
        ▼
compliance.py     grounded, template-based compliance response
        │
        ▼
contracts.py      retrieval_status / retrieved_chunks / compliance_assessment
```

### Chunking

- Character-based (`chunk_size=1200`, `chunk_overlap=200` by default) because
  the corpus mixes English and Devanagari OCR text where token counts vary.
- Chunks **never cross page boundaries**, so every result has an exact page.
- Overlap is applied sentence-by-sentence; over-long sentences are split at
  word boundaries without dropping words.
- Pages containing only a stub (cover/footer) are skipped; short trailing
  fragments on usable pages are kept.
- Section headings are detected with conservative patterns and carried
  forward. If no heading is found, `section` is `None` instead of guessed.

### Embeddings and vector store

- Default: TF-IDF (`ngram_range=(1, 2)`, 20 000 features, sublinear TF) with
  L2-normalised vectors. This is **lexical** retrieval: strong for exact
  regulatory terminology, weaker for paraphrases. It is chosen because it is
  offline, deterministic, and requires no model download.
- Optional: `--embedding-backend sentence-transformer` uses a dense model
  (default `sentence-transformers/all-MiniLM-L6-v2`) if the optional
  `sentence-transformers` package is installed. Save/load stores the model
  name, not its weights.
- Store: an in-process NumPy cosine store persisted as `vectors.npy` +
  `records.json` + `meta.json`. It is appropriate for this small corpus and is
  isolated behind a small `add/search/save/load` surface so FAISS, Chroma, or
  pgvector can replace it without touching the retriever or contracts.

### Retrieval and evidence handling

- Default `top_k=5`, `min_similarity=0.08` (both configurable).
- Results below the threshold are discarded; near-duplicate chunks are removed.
- If nothing passes the threshold:
  - `retrieval_status` = `no_relevant_information`
  - `retrieved_chunks` = `[]`
  - `compliance_assessment.status` = `INSUFFICIENT_EVIDENCE`
- If evidence is found:
  - `retrieval_status` = `completed`
  - `compliance_assessment.status` = `REQUIRES_REVIEW`
  - the reasoning quotes the number of passages and their sources/pages.

`no_relevant_information` and `INSUFFICIENT_EVIDENCE` are implementation-level
values chosen because the contract's failure-state enumeration is **Pending**.
They are documented here so they can be reviewed and aligned later.

## Contract usage

Input (CONTRACTS.md §7.2):

```json
{
  "claim_id": "claim-example-id",
  "claim_context": {"diagnosis_code": "A01.1", "claim_amount": 25000},
  "compliance_query": "cashless claim settlement and authorisation"
}
```

Output (CONTRACTS.md §7.4):

```json
{
  "retrieval_status": "completed",
  "retrieved_chunks": [
    {
      "text": "verbatim source passage",
      "source": "Master Circular on Health Insurance Business (IRDAI/HLT/CIR/PRO/84/5/2024)",
      "page_or_section": "p. 26, I. All the Insurers shall: -",
      "document_title": "Master Circular on Health Insurance Business",
      "doc_id": "irdai_health_master_circular_2024",
      "page_number": 26,
      "section": "I. All the Insurers shall: -",
      "score": 0.2069,
      "chunk_id": "..."
    }
  ],
  "compliance_assessment": {
    "status": "REQUIRES_REVIEW",
    "reasoning": "Retrieved 5 regulatory passage(s) ... This output does not determine whether the claim complies ... does not establish fraud, and does not by itself justify rejection of a claim."
  }
}
```

`ComplianceResponse.to_workflow_state_fields()` returns
`{"rag_result": <the dict above>}` for the proposed LangGraph state.

## Install and run

```powershell
python -m pip install -r rag/requirements.txt

# Build the index (writes rag/index/, which is gitignored)
python -m rag.cli ingest --corpus rag/data --index-dir rag/index

# Retrieve passages only
python -m rag.cli query --index-dir rag/index `
  --query "cashless claim settlement and authorisation"

# Contract-shaped assessment
python -m rag.cli assess --index-dir rag/index `
  --query "pre-existing disease waiting period"
```

Python API:

```python
from rag.pipeline import RagPipeline

pipeline = RagPipeline.load("rag/index")
result = pipeline.retrieve("renewal of health insurance policy")
print(result.retrieval_status)
for chunk in result.chunks:
    print(chunk.source, chunk.page_or_section, chunk.score)

response = pipeline.assess(
    {
        "claim_id": "claim-1",
        "claim_context": {"diagnosis_code": "A01.1"},
        "compliance_query": "grievance redressal",
    }
)
payload = response.to_contract_dict()
```

Run tests:

```powershell
python -m pytest rag/tests -q
```

## Verification results

Environment: Python 3.11.9, pdfplumber 0.11.11, scikit-learn 1.8.0.
Corpus indexed: 1 document, **62 chunks**. Default `top_k=5`,
`min_similarity=0.08`.

| Query | Status | Best score | Evidence |
| --- | --- | --- | --- |
| cashless claim settlement and authorisation | completed | 0.2069 | 5 chunks, p. 26 / p. 23 |
| pre-existing disease waiting period | completed | 0.3502 | 3 chunks |
| renewal of health insurance policy | completed | 0.1997 | 5 chunks |
| grievance redressal and claim rejection | completed | 0.1647 | 3 chunks |
| volcano submarine glacier weather forecast | no_relevant_information | — | 0 chunks, `INSUFFICIENT_EVIDENCE` |

Automated tests: **46 passed**, covering document loading (including the real
IRDAI PDF), chunking (page boundaries, overlap, section headings, long
sentences, no word loss), embeddings and persistence, vector search, retrieval
thresholds, contract shape, grounded reasoning, verbatim-source checks,
no-evidence handling, and end-to-end ingestion of both fixture and real
corpora.

## Limitations

- **Single-document corpus.** The answers are limited to this Master Circular.
  Many claim scenarios need other IRDAI regulations (for example policyholder
  protection, health product, or claims-related circulars). Add genuine
  documents to `rag/data` and re-ingest; do not add unofficial copies.
- **Lexical default.** TF-IDF can miss paraphrases and synonyms. Use the
  optional sentence-transformer backend for dense retrieval, or add a reranker.
  The default remains offline and deterministic for reproducibility.
- **OCR quality.** The PDF is a bilingual OCR text layer. Hindi text is partly
  garbled and some English table cells are fragmented. Retrieval therefore
  favours pages with clean English prose.
- **Best-effort sections.** Section headings come from conservative patterns;
  OCR numbering can produce odd labels such as `I. All the Insurers shall: -`.
  Page numbers are reliable; sections are not guaranteed.
- **No reranker, query expansion, or LLM summarisation.** Not implemented in
  Phase 3; the extractive response is intentional.
- **Similarity threshold is a retrieval setting, not a legal threshold.**
  Changing it changes recall/precision; it does not change the regulation.
- **Retrieved text is evidence, not a verdict.** It is not proof of fraud, not
  grounds for automatic rejection, and not legal advice. A human reviewer and
  the future LangGraph decision agent must interpret it.

## Files

| File | Responsibility |
| --- | --- |
| `rag/config.py` | Chunking, embedding, and retrieval settings |
| `rag/sources.py` | Verified IRDAI source metadata registry |
| `rag/documents.py` | Corpus discovery, PDF/text loading, text cleaning |
| `rag/chunking.py` | Page-bounded sentence-aware chunking, section detection |
| `rag/embeddings.py` | TF-IDF and optional sentence-transformer embeddings |
| `rag/vector_store.py` | Persistent NumPy cosine vector store |
| `rag/retriever.py` | Search, thresholding, duplicate removal, citations |
| `rag/contracts.py` | Contract input/output dataclasses and status values |
| `rag/compliance.py` | Grounded, template-based compliance response |
| `rag/pipeline.py` | Ingestion, index persistence, load/query/assess |
| `rag/cli.py` | `ingest`, `query`, and `assess` commands |
| `rag/tests/` | 46 tests; fixture text is clearly labelled synthetic |
| `rag/data/irdaihealth.pdf` | Genuine IRDAI Master Circular (source above) |

## Unchanged boundaries

Phase 3 does not modify `backend/`, `ml/`, the frontend, `PROJECT_CONTEXT.md`,
or `CONTRACTS.md`. LangGraph and the final decision agent remain future work.
