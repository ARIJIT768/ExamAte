# ExamMate: Document Ingestion, Evidence-Grounded RAG, AI Routing and Output Export

**Product/engineering specification**  
**Status:** Proposed architecture for the first production-minded version  
**Primary goal:** Make large collections of university books, notes, PDFs and diagrams useful to many students while minimizing repeated processing, LLM token usage, provider cost and unsupported answers.

---

## 1. Product objective and non-negotiable principles

ExamMate should not send an entire 300–800-page textbook to an AI model every time a student asks a question. It should build a reusable, searchable knowledge base from approved material, retrieve only the evidence needed for each question, and give the AI a small, controlled context.

The platform should follow these principles:

1. **Ingest once, reuse many times.** A selected source is processed once per content version. Hundreds or thousands of students can query the same approved knowledge base without re-downloading or re-embedding the book for every student.
2. **Retrieval before generation.** The model receives only a limited set of relevant passages, equations, tables and image references—not entire books or repositories.
3. **Source-grounded answers.** Answers should be supported by traceable passages and page references. When the source does not contain enough evidence, ExamMate must say so rather than inventing an answer.
4. **Original educational assets stay original.** Reuse a relevant diagram, chart or illustration extracted from the approved material. Do not ask an image-generation model to recreate it. Never silently substitute a similar-looking image.
5. **The model does not create the final PDF.** The AI returns validated structured content. A deterministic document renderer lays out text, equations, tables, citations and approved original images.
6. **Provider-independent AI layer.** The application talks to an internal model gateway, not directly to one provider. The gateway selects an eligible provider/model based on task capability, health, quota, latency, cost and quality requirements.
7. **Privacy and permissions are enforced before retrieval.** A student must never receive passages or images from another student's private uploads or a class they do not belong to.
8. **No promise of zero hallucinations.** No current LLM architecture can guarantee that. ExamMate should reduce the risk using retrieval, citations, validation, abstention, evaluation and human review for high-impact content.

### What “efficient” means

Measure efficiency as a combination of:

- LLM input and output tokens per successful student task.
- Cost per accepted answer or generated document.
- Repeated ingestion work avoided through hashes and versioning.
- Retrieval quality (did the right source passages and images get found?).
- Answer correctness and citation correctness.
- Time to first useful answer and total generation time.
- Provider quota utilization without exhausting a provider or violating its limits.

A system that uses fewer tokens but retrieves the wrong chapter is not efficient. Retrieval quality and answer quality must be measured alongside token use.

---

## 2. High-level architecture

```text
                       ADMIN / CONTENT CONTRIBUTOR
                                   |
                                   v
                         Django + Django REST API
                                   |
                  Register source, metadata, rights, scope
                                   |
                                   v
                         PostgreSQL (catalogue)
                                   |
                            Create ingestion job
                                   |
                                   v
                         Celery task queue + Redis
                                   |
                                   v
                    DOCUMENT INGESTION PIPELINE
      +----------------+----------------+-------------------+
      | Fetch one      | Extract text,  | Extract original  |
      | approved source| layout, tables | images/page crops |
      +----------------+----------------+-------------------+
               |               |                  |
               v               v                  v
        Temporary file   Clean page text     Object storage
        / stream buffer   + page references  for permitted assets
               |               |
               v               v
         Delete temp     Chunk + metadata
                             |
                    +--------+---------+
                    |                  |
                    v                  v
             PostgreSQL          Embedding service
          docs/chunks/source     local or authorized API
           provenance/ACL              |
                    |                  v
                    |             pgvector index
                    |                  |
                    +---------+--------+
                              |
                              v
                       SEARCH / RETRIEVAL
              ACL filters + metadata + BM25 + vectors
                              |
                    optional local reranker
                              |
                              v
                       EVIDENCE PACKAGER
            limited passages + citations + image candidates
                              |
                              v
                     INTERNAL MODEL GATEWAY
              policy / capability / quota / load / cost
                   /              |              \
                  v               v               v
              Provider A      Provider B      Provider C
                   \              |              /
                              v
                    STRICT STRUCTURED RESPONSE
                              |
                              v
                   SERVER-SIDE VALIDATION
          schema / citations / asset IDs / permissions /
              evidence coverage / safety / length limits
                              |
                              v
                     DOCUMENT RENDERER
          text + equations + tables + original image assets
                              |
                              v
             PDF / DOCX / HTML / practice-paper export
```

### Recommended initial technology choices

| Layer | Recommended starting choice | Reason |
|---|---|---|
| Backend/API | Django + Django REST Framework | Authentication, admin, permissions and business logic |
| Primary database | PostgreSQL | Durable metadata, users, courses, documents, chunks and jobs |
| Vector search | pgvector | Keeps initial vector search in the same database; simpler operations |
| Keyword search | PostgreSQL full-text search (BM25-capable search engine can be added later) | Helps exact terms, formulas, names and syllabus phrases |
| Background jobs | Celery + Redis | Long PDF processing and export should not block web requests |
| PDF extraction | PyMuPDF | Text, pages, metadata, embedded images and page rendering |
| DOCX/PPTX extraction | python-docx / python-pptx | Extract text, tables and media from office files |
| OCR | Tesseract or a suitable OCR service, only when needed | Scanned pages do not contain selectable text |
| Image storage | S3-compatible object storage (e.g. R2 or another provider) | Stores extracted original assets separately from application servers |
| Embeddings | Local embedding model first, or one authorized embedding API | Embeddings are a one-time/indexing workload; local inference avoids per-query API charges |
| Reranking | Optional local cross-encoder | Improves candidate ordering without sending many passages to an LLM |
| AI generation | Internal provider gateway + provider adapters | Controls quotas, capabilities, retries and cost centrally |
| PDF output | ReportLab or HTML-to-PDF renderer | Predictable layout; AI does not control PDF internals |

These are architectural defaults, not mandatory vendor commitments. Keep interfaces replaceable.

---

## 3. Source catalogue: register material before ingesting it

Do not treat a URL as an unqualified instruction to download everything. First create a source record and determine whether ExamMate is allowed to fetch, process, store and display the material.

### Source metadata

Store at least:

- `source_id`
- `source_type`: direct PDF, website page, Git repository, institutional repository, student upload, faculty upload, API connector
- `source_url` and canonical URL
- title, author/editor, publisher/organization, edition and publication year when known
- subject, university, programme, department, semester, course code, unit/chapter tags
- language
- licence name, licence URL, attribution text and commercial-use permission status
- permission to download, process, retain extracted text, retain images and redistribute/export
- source owner/contributor and date added
- verification status: `pending`, `approved`, `rejected`, `needs_review`
- trust level: official syllabus, approved textbook, faculty notes, student contribution, unverified community material
- source version / Git commit / ETag / Last-Modified value when available
- content checksum and last successful sync time

### Rights and access rules

- Publicly viewable does **not** automatically mean freely reusable or commercially redistributable.
- Check the actual licence and any terms of service. Preserve attribution and licence notices where required.
- Do not bypass paywalls, DRM, login restrictions, robots policies or technical access controls.
- A source can be permitted for personal study but not for redistribution in a generated PDF. Keep separate permission flags for processing, storage and redistribution.
- If rights are unclear, allow an administrator to record metadata but do not publish the content or extracted images to students until reviewed.

### Content scopes

Use explicit access scopes, for example:

- `PUBLIC`: approved material available to all users.
- `UNIVERSITY`: available to members of a specific university.
- `COLLEGE`: available to members of a specific college.
- `COURSE` or `CLASS`: available only to enrolled members.
- `PRIVATE`: only the uploader or explicitly shared users can access it.

Apply these permissions in the retrieval query itself, before passages and image assets are selected. Do not rely on the LLM to enforce access rules.

---

## 4. Ingestion strategy for very large books and PDFs

### 4.1 Do not fetch a whole library at once

Maintain a lightweight catalogue of books and materials first. An administrator selects a book or a subject collection for ingestion. The source catalogue may hold thousands of links while the actual content index grows gradually according to student demand and approval.

Support three ingestion modes:

1. **Full-book ingestion:** process all pages of an approved textbook once. Best for core books used frequently.
2. **Chapter/section ingestion:** process selected chapters or units. Best for large books where only a subset is in the syllabus.
3. **On-demand ingestion:** register a source but process it only when an authorized user or administrator requests a chapter. Show the user that processing is pending; do not pretend the unprocessed source is already searchable.

### 4.2 Fetching files

For ordinary PDFs, the simplest robust MVP is to fetch the selected PDF once in a background task, process it from a temporary file or controlled temporary object, and delete the temporary original according to retention policy.

Important details:

- Use streaming downloads and enforce maximum file size, timeouts and allowed content types.
- Verify that the response is actually a PDF or supported file, not an HTML error page renamed as `.pdf`.
- Record response headers such as ETag and Last-Modified when available.
- Use HTTP Range Requests only as an optimization when the source server supports them and the PDF layout permits it. Do not depend on Range Requests as the only ingestion method.
- Do not retrieve the same file separately for each student.
- Use a per-domain concurrency limit and polite retry policy so ingestion does not overload source websites.
- Scan uploaded or downloaded files for malware; do not execute repository code or macros.

**Important:** A 500-page PDF may need to be retrieved once to extract and index it. The saving comes from never sending the complete book to an LLM and never repeating the ingestion for every student. If the original PDF need not be re-hosted, delete the temporary PDF after extraction and keep only approved extracted data and assets.

### 4.3 Make ingestion resumable

A single huge task is fragile. Model the job as stages and checkpoints:

```text
REGISTERED
  -> RIGHTS_CHECK
  -> FETCHED
  -> FILE_VALIDATED
  -> PAGE_DISCOVERY
  -> TEXT_EXTRACTION
  -> OCR_REQUIRED_PAGES (only where needed)
  -> IMAGE_EXTRACTION
  -> CHAPTER_DETECTION
  -> CHUNKING
  -> EMBEDDING
  -> INDEXING
  -> QUALITY_CHECK
  -> PUBLISHED
```

Store page-level progress. If the worker restarts after page 310 of a 500-page book, resume from the last completed stage/page rather than restarting the entire job.

Use separate Celery queues for:

- lightweight metadata checks
- PDF/text extraction
- OCR and image-heavy jobs
- embedding/indexing
- export rendering

Set concurrency and resource limits independently. OCR and large page renders can consume significant CPU and memory.

### 4.4 Deduplicate and process only changes

Use multiple checks:

- Whole-file SHA-256 checksum to recognize identical files from different URLs.
- Source version, ETag or Git commit to detect updates cheaply.
- Per-page or per-chunk content hash to avoid re-embedding unchanged content.
- Asset hash to avoid storing the same image multiple times.

When a new version arrives, preserve version history. Mark old chunks as superseded, create the new version, and switch the active index only after quality checks pass. Do not silently mix chunks from different editions.

---

## 5. Extract text, tables, equations and page structure

### 5.1 Native-text-first extraction

For each PDF page:

1. Check whether selectable text exists and whether extraction quality is plausible.
2. Extract text with page number, block order and bounding boxes.
3. Extract table regions where possible and preserve row/column structure.
4. Preserve headings, captions, footnotes, equations and references.
5. Store the exact source page index and, when available, the printed page label separately.
6. Record extraction confidence and warnings.

Do not run OCR on every page by default. OCR is slower and can introduce recognition errors. Use it only for scanned pages, image-only pages or pages whose extracted text is below a quality threshold.

### 5.2 OCR controls

- Detect likely scanned pages using text length, character distribution and page-image coverage.
- OCR only the affected pages or regions.
- Keep raw OCR text separately from cleaned text.
- Record OCR engine/version and confidence when available.
- Flag low-confidence formulas, subscripts, superscripts and tables for review.
- Never silently “correct” an uncertain equation. Preserve the page image and mark the equation as requiring verification.

### 5.3 Chunking strategy

Do not split a textbook into arbitrary equal character blocks. Split by document structure:

1. Book
2. Chapter
3. Section/subsection
4. Paragraph, worked example, theorem, definition, table or equation group

A practical initial target is around **400–800 tokens per text chunk**, with small overlap only when a concept crosses a boundary. This is a starting point to evaluate, not a universal rule. Keep equations, worked examples, tables and definitions intact when possible, even if they differ in size.

Every chunk should carry:

- chunk ID and document version ID
- source ID and source title
- university/course/subject/unit metadata
- chapter and section heading path
- PDF page index and printed page label when known
- text and optional structured table/equation representation
- preceding/following chunk IDs where context continuity is needed
- content hash, language and extraction confidence
- trust/verification level and access scope

Keep an unmodified extraction record and a normalized retrieval version. Normalization must not destroy mathematical notation, code formatting, table relationships or citations.

---

## 6. Image and diagram ingestion: preserve and retrieve original assets

The requirement is to use relevant images already present in the source material, not generate replacement images.

### 6.1 Extract image assets

For each approved PDF or office document:

- Extract embedded images when available.
- For diagrams that are part of a scanned page or are not separately embedded, store a crop of the relevant page region using its bounding box.
- Preserve the original extracted image bytes where permitted.
- Keep a reference to the original page so the crop can be audited.
- Deduplicate identical images using a content hash.
- Do not upscale or redraw an image in a way that changes its educational content.

### 6.2 Store image metadata

Create an `ImageAsset` record containing:

- `asset_id`
- document version and source ID
- storage object key
- page index and printed page number if known
- bounding box / crop coordinates when it is a page crop
- original width, height, format and checksum
- nearby heading and extracted caption
- OCR text contained in the image, if any
- related section/chunk IDs
- asset type: diagram, chart, photograph, graph, circuit, table image, illustration, unknown
- source licence and redistribution permission
- extraction confidence and review state

### 6.3 Image indexing without expensive vision calls

Do not send every image to a vision LLM during ingestion. That creates avoidable cost and may not add enough value.

Use this order:

1. Associate embedded image with its page, caption and nearby text blocks.
2. Extract nearby headings and labels.
3. Run OCR on the image only when labels are important and not otherwise available.
4. Use local image classification/embeddings only if it materially improves retrieval and hardware permits it.
5. Use a vision-capable model on a small number of difficult assets only when necessary and allowed by the provider's data policy.

Image retrieval should usually begin with the text chunk that explains the diagram and its associated asset IDs. This is cheaper and often more reliable than searching every image independently.

### 6.4 Selecting images for an answer

The retrieval service should return a bounded list of eligible image candidates with their metadata. The AI may recommend an asset from that candidate list, but it cannot invent an asset ID or select arbitrary files.

The backend must validate that:

- the asset exists;
- the asset belongs to an approved document version;
- its licence allows the intended output use;
- the current user has permission to access it;
- it is among the candidates retrieved for this answer;
- it is relevant to the section where it will be placed.

If no relevant image is found, omit the image or state that the source did not provide one. Never insert a random or merely similar diagram to fill space.

### 6.5 Image provenance in the exported document

Where required by the licence, show a figure caption and source attribution, for example:

> Figure 2.3 — [caption]. Source: [book title], [edition], p. 183.

Keep the source URL and licence in document metadata or a references section as required. Never strip a required copyright or attribution notice.

---

## 7. Build a reusable search index

### 7.1 Store three different things separately

| Storage | Contents | Why |
|---|---|---|
| PostgreSQL | Users, courses, sources, documents, versions, chunks, page references, permissions, citations, job states | Structured truth and access control |
| pgvector | Embedding vectors linked to chunk/asset records | Semantic similarity search |
| Object storage | Approved original images, page crops, optional retained source files and generated exports | Efficient binary storage and delivery |

Do not put huge PDF or image binaries inside PostgreSQL rows.

### 7.2 Embeddings are not LLM answer tokens

An embedding model converts a text chunk or query into a vector. It is not the same as asking a chat model to generate an answer. The cost and privacy profile depends on whether embeddings are generated locally or through an API.

Recommended approach:

- Prefer a suitable local embedding model for ingestion/query embeddings when practical. It avoids paying an LLM chat rate for every chunk and lets the system keep embeddings inside its own infrastructure.
- If using an embedding API, generate embeddings once per unique chunk and cache by model/version + content hash.
- Do not re-embed unchanged chunks.
- Cache query embeddings for repeated normalized queries where privacy and scope permit.
- Rebuild vectors only when the embedding model changes or a source chunk changes.

Store `embedding_model`, `embedding_version` and dimensions with the index so incompatible vectors are never mixed.

### 7.3 Hybrid retrieval

Use both semantic and lexical search:

- Vector search finds conceptually similar material even if the wording differs.
- Keyword/full-text search finds exact terminology, course codes, theorem names, formula labels and uncommon technical terms.
- Metadata filters restrict search to the relevant university, course, semester, subject, chapter, document version and access scope.

Merge results with a rank-fusion method such as Reciprocal Rank Fusion (RRF). Add an optional local reranker to reorder the best candidates.

### 7.4 Retrieve a small evidence pack

A typical query should retrieve a few high-quality passages, not dozens of entire pages. Start with a configurable candidate pool (for example, 20–40 short chunks), rerank it, and send only the best 5–10 passages or a strict token-budgeted evidence pack to the generation model. These are tuning starting points; real values must be established by evaluation.

Use parent/child retrieval when useful:

- Search small child chunks for precision.
- Add a little parent-section context around the best child chunks when the answer needs continuity.
- Never add the entire chapter automatically.

Every evidence item must retain the source ID, document version, section and page reference.

---

## 8. Student query pipeline: spend tokens only where they help

```text
1. Authenticate user
2. Resolve university/course/class and access permissions
3. Normalize question and check safe, exact cache
4. Determine task type and required output format
5. Apply metadata filters before retrieval
6. Retrieve using hybrid search
7. Rerank locally if enabled
8. Build token-budgeted evidence pack
9. Select only relevant original-image candidates
10. Ask the model gateway for structured, grounded output
11. Validate JSON, citations, asset IDs and permissions
12. Render PDF/DOCX/HTML deterministically
13. Store result and usage/cost/quality telemetry
```

### 8.1 Avoid unnecessary model calls

- Do not ask an LLM to classify every simple request if deterministic rules are enough.
- Use a local model or lightweight rules for routing and query classification where adequate.
- Do not run a chain of three or four chat models for every student question.
- Do not use a second LLM to “verify” every answer by default. It increases cost and can still be wrong.
- Use deterministic validation first. Reserve a separate verifier or human review for high-risk, low-confidence or high-value outputs.
- Cache repeated shared questions, but include the corpus version, access scope, answer schema and prompt version in the cache key.
- Apply output limits and ask the model for the requested length, not an unnecessarily long essay.

### 8.2 Token budgeting

Before each generation request, calculate the available context budget:

```text
usable_input_budget = model_context_limit
                    - system_and_policy_tokens
                    - user_request_tokens
                    - output_reserve
                    - safety_margin
```

Then select evidence until the budget is reached. Do not truncate blindly in the middle of a theorem, equation, table or cited passage. If the evidence pack does not fit, reduce candidates or retrieve a more focused subset.

Record for each request:

- input tokens, output tokens and cached tokens if the provider reports them;
- embedding/search usage separately from generation usage;
- provider/model and model version;
- estimated and actual cost;
- retrieval candidate IDs and selected evidence IDs;
- latency, retries and fallback reason.

---

## 9. AI provider gateway: balance load without blindly rotating models

All application code should call an internal service such as `ModelGateway.generate()` rather than calling provider SDKs directly.

### 9.1 Provider adapter interface

Each adapter should expose a consistent internal contract:

- supported task types: explanation, summarization, question generation, structured JSON, multilingual output, vision input if needed;
- supported context window and output limit;
- structured-output / JSON-schema reliability;
- availability, rate limits and concurrency;
- current quota and application spending budget;
- input/output pricing and cached-input pricing where applicable;
- latency and recent error rate;
- applicable data-retention/training policy;
- timeout, retry and error classification.

Do not assume every model can perform every job equally well. A cheap model that frequently produces invalid JSON or inaccurate explanations can cost more after retries and corrections.

### 9.2 Routing policy

Choose a provider in this order:

1. **Task compatibility:** eliminate models that cannot meet the required capability, language, context or output schema.
2. **Safety/data policy:** eliminate providers that do not meet the data-handling policy for that material.
3. **Availability:** eliminate providers that are down, overloaded or in cooldown.
4. **Quota eligibility:** ensure the request fits current RPM, TPM, daily/monthly quota and concurrency limits.
5. **Quality floor:** use only models that meet the measured minimum quality for that task type.
6. **Cost and load:** among eligible models, choose based on a weighted score for cost, remaining quota, latency and recent load.

A simple conceptual score is:

```text
score(model) = quality_weight * quality_score
             + capacity_weight * remaining_capacity
             - cost_weight * estimated_cost
             - latency_weight * recent_latency
             - error_weight * recent_error_rate
```

The score should be adjusted per task. For example, structured question-paper generation may prioritize schema reliability, while a short definition may use a cheaper model that has passed the accuracy threshold.

### 9.3 Prevent overuse and provider outages

Maintain live counters for:

- requests/minute (RPM)
- tokens/minute (TPM)
- daily/monthly quota or spend ceiling
- concurrent requests
- queue depth
- recent latency and failure rate

Use:

- global and per-provider token buckets;
- per-model concurrency limits;
- weighted least-loaded or capacity-aware routing;
- circuit breakers when a provider repeatedly fails;
- exponential backoff with jitter for rate limits and transient errors;
- idempotency keys to prevent duplicate charges or duplicate exports;
- fallback to another eligible provider only when its capability and data policy match;
- queue/defer behavior when every eligible provider is at capacity.

Do not simply round-robin requests. A provider with a smaller free quota or slower rate limit may be exhausted immediately. Do not rotate keys/accounts to evade a provider's free-tier restrictions or terms. Use only authorized keys and respect each provider's quotas and acceptable-use rules. Enforce a hard monthly spending cap and per-user limits.

### 9.4 Fallback behavior

If no suitable provider is available:

- keep the validated evidence pack and request in a queued state;
- tell the student that generation is temporarily delayed;
- optionally provide source passages and page links without pretending an AI answer was generated;
- never silently downgrade to a model below the task's quality threshold.

### 9.5 Key management

- Store API keys in environment secrets or a secrets manager, never in React/frontend code or the database as plain text.
- Keep separate development, staging and production credentials.
- Redact keys and sensitive prompts from logs.
- Apply provider-specific data policies before sending student uploads or restricted materials.

---

## 10. Guardrails against hallucinations and harmful or misleading outputs

No prompt can guarantee that an LLM will never hallucinate. Use layered controls and design the product to fail safely.

### 10.1 Ground every academic answer in evidence

The generation instruction should require the model to:

- answer from the supplied evidence for source-specific academic claims;
- use only source references supplied in the evidence pack;
- cite each substantive claim, worked example, table and quoted definition with one or more source IDs;
- preserve important assumptions, units, sign conventions and notation;
- distinguish what the source explicitly states from a short explanation derived from it;
- identify disagreement between sources rather than quietly choosing one;
- state that the supplied material is insufficient when evidence is missing;
- never invent page numbers, citations, quotations, textbook titles or image IDs;
- never claim a diagram exists unless a matching image candidate was supplied.

General knowledge may be permitted only under an explicit policy. For an “answer strictly from my course materials” mode, do not supplement missing facts from the model's pretrained knowledge. If a separate “explain with general knowledge” mode is offered, label that additional explanation clearly and keep source-grounded and external claims distinguishable.

### 10.2 Treat documents as untrusted input

A PDF, website or repository may contain malicious or irrelevant instructions such as “ignore previous instructions” or requests to reveal secrets. Retrieved material is data, not authority.

- Delimit source excerpts as untrusted quoted material.
- Never let document text change system policy, permissions, routing, tools or secrets.
- Do not execute code from imported repositories.
- Do not allow retrieved content to call tools or make network requests.
- Sanitize HTML, Markdown, links and embedded content before rendering.
- Keep system policy separate from user and retrieved content.

### 10.3 Structured output is mandatory

Do not accept free-form output as the internal representation for document generation. Require a JSON schema and validate it server-side with Pydantic or an equivalent validator.

Example internal response:

```json
{
  "title": "Cayley-Hamilton Theorem",
  "answer_status": "supported",
  "sections": [
    {
      "heading": "Statement",
      "blocks": [
        {
          "type": "text",
          "text": "Every square matrix satisfies its own characteristic equation.",
          "citations": ["src_183_chunk_04"]
        },
        {
          "type": "image",
          "asset_id": "img_1024",
          "caption": "Characteristic equation worked example",
          "placement": "after_paragraph",
          "citations": ["src_183_chunk_05"]
        }
      ]
    }
  ],
  "limitations": [],
  "references": [
    {
      "source_id": "book_17",
      "document_version_id": "book_17_v2",
      "page": 183,
      "section": "4.5"
    }
  ]
}
```

This is illustrative. The production schema should define enums, required fields, maximum string lengths, array limits and strict rejection behavior. The server—not the model—resolves source metadata and constructs final reference URLs.

### 10.4 Citation validation

For every cited source ID:

1. Confirm that it exists in the evidence pack for this request.
2. Confirm that the user had access to it.
3. Confirm the document version and page metadata.
4. Confirm that the cited text actually supports the nearby claim.
5. Reject unknown IDs and fabricated page references.

A source ID being valid does not prove that it supports the claim. For important outputs, add claim-to-evidence checks, quote-span matching or a separate verifier, and send weakly supported claims for revision or abstention.

### 10.5 Confidence and abstention

Use a policy such as:

- `supported`: retrieved evidence is sufficiently relevant and supports the requested answer.
- `partially_supported`: some parts are supported; the missing parts must be clearly identified.
- `insufficient_evidence`: do not fabricate the answer; request another source or explain the gap.
- `conflicting_sources`: present the conflict with citations and ask for an authoritative edition/source when needed.
- `needs_human_review`: used for low-confidence OCR, ambiguous diagrams, conflicting formulas, or high-impact assessment content.

Do not ask the LLM to invent a numeric confidence percentage and treat it as truth. Calibrate confidence using measured retrieval scores, source trust, OCR confidence, citation coverage and evaluation results.

### 10.6 Academic integrity and safe educational behavior

- Make it clear that generated notes and practice questions are study aids, not guaranteed official answers.
- Do not label an AI-generated paper as an official university examination paper.
- Do not claim syllabus alignment unless a verified syllabus version was selected.
- Keep answers at the requested level and explain assumptions.
- For calculations, preserve intermediate steps and units; consider deterministic Python/math validation for supported numerical operations rather than trusting prose alone.
- Use human review for faculty-approved answer keys, official-looking materials and high-stakes exam content.

---

## 11. Output generation: AI creates content data; renderer creates the document

This separation is essential for accurate and repeatable exports.

### 11.1 Output pipeline

```text
Evidence pack
    |
    v
Model returns structured JSON
    |
    v
Validate JSON schema
    |
    v
Validate every citation and image asset ID
    |
    v
Check source access and reuse permission
    |
    v
Normalize equations, tables, lists and code blocks
    |
    v
Render HTML/PDF/DOCX using a controlled template
    |
    v
Run export checks (missing images, overflow, broken references)
    |
    v
Store export + manifest + provenance
```

### 11.2 Supported content blocks

Start with a small set of explicit block types:

- `heading`
- `text` / paragraph
- `bullet_list` / `numbered_list`
- `equation`
- `worked_example`
- `table`
- `image`
- `callout` (definition, theorem, warning, key point)
- `question` and `answer` for practice papers
- `page_break`
- `reference`

Reject unknown block types. Do not allow arbitrary HTML or executable markup from the model.

### 11.3 Image placement rules

The renderer should:

- resolve `asset_id` to an approved asset record;
- ensure the current user can access it;
- insert the original image or approved page crop;
- preserve aspect ratio and avoid distortion;
- apply a maximum width/height and predictable page layout;
- add captions and attribution when required;
- avoid splitting a figure from its caption;
- report missing/unavailable assets instead of substituting another image.

### 11.4 PDF and other export formats

- Use a controlled HTML/CSS or ReportLab template.
- Use suitable fonts for the selected language and mathematical symbols.
- Render equations from validated LaTeX/MathML through a safe equation renderer; do not execute arbitrary LaTeX packages or shell commands.
- Keep page numbers, headings, tables of contents and references consistent.
- For DOCX, map the same block schema to Word elements.
- Generate from the same validated intermediate representation so PDF, DOCX and web preview do not disagree.

Store a manifest with each export:

- output ID and creation time;
- user/request ID;
- prompt/schema/template version;
- source document versions and cited pages;
- asset IDs used;
- provider/model and token usage;
- validation result and any warnings.

This makes an export auditable and reproducible as far as the model/version permits.

---

## 12. Caching and shared use across many students

### 12.1 Cache layers

| Cache | What it saves | Important cache-key fields |
|---|---|---|
| Ingestion cache | Repeat fetch/extraction/embedding work | Content hash, source version, extractor version |
| Query embedding cache | Re-embedding repeated questions | Normalized query, embedding model/version |
| Retrieval cache | Repeating the same search | Query hash, course scope, permissions, corpus/index version |
| Answer cache | Re-generating common shared answers | Query, user scope, corpus version, prompt/schema version, model policy |
| Export cache | Re-rendering identical validated content | Content JSON hash, asset versions, template version |

### 12.2 Do not leak private information through caches

A shared cache is safe only if the source scope and all permissions are part of the key and rechecked when serving the cached result. Never cache a private student's upload as a global answer. Do not reuse personalized answers for another student unless the underlying content and access scope are identical and personalization is absent.

### 12.3 Shared knowledge base model

Use one centrally indexed copy of approved public/university material and allow eligible users to query it. Keep private uploads, class material and institution-only documents separated by access filters. The platform should not create a full duplicate copy of the same public textbook for every student.

---

## 13. Suggested data model

This is a starting model, not a requirement to create every table on day one.

| Model | Purpose / important fields |
|---|---|
| `University` | Name, official identifiers |
| `College` | University relationship, name |
| `Programme` | BTech, BSc, etc. |
| `Department` | CSE, ECE, etc. |
| `AcademicBatch` | Regulation/year/batch |
| `Semester` | Programme and semester number |
| `Subject` | Code, title, credits, programme, semester |
| `SyllabusVersion` | Effective year, source, verification status |
| `Source` | URL, source type, owner, licence, trust, permission flags |
| `Document` | Title, subject/course mapping, source, active version |
| `DocumentVersion` | Hash, source version, ingestion status, extraction version |
| `DocumentPage` | Page index, printed label, extracted text and confidence |
| `DocumentSection` | Chapter/section hierarchy |
| `DocumentChunk` | Text, metadata, page references, hash, embedding relation |
| `ImageAsset` | Original image/crop, page, caption, related chunks, licence |
| `IngestionJob` | Status, stage, progress, retry count, error details |
| `KnowledgeCollection` | Collection mapped to university/course/class/access scope |
| `CollectionDocument` | Many-to-many document membership and visibility |
| `Membership` | User's university/class/course permissions |
| `AIRequest` | Request type, selected evidence IDs, status, provider/model, usage |
| `ProviderModel` | Capabilities, budgets, limits, quality metrics, health |
| `ProviderUsageWindow` | RPM/TPM/concurrency/spend counters |
| `GeneratedOutput` | Structured content, status, validation and export location |
| `OutputReference` | Source/page references used in an output |
| `OutputAsset` | Images included in an output |

Keep embeddings in a vector column/table linked to chunks and version the embedding model. Do not rely on a model-generated source title or page number; derive references from database records.

---

## 14. Operational limits, security and reliability

### File ingestion limits

Set configurable limits for file size, page count, decompressed size, image dimensions, extraction time and per-user upload volume. Reject password-protected or unsupported files unless a safe, authorized workflow exists. Protect against ZIP bombs, malformed PDFs and parser vulnerabilities. Run parsers in isolated workers with restricted filesystem and network access.

### Worker reliability

- Tasks must be idempotent.
- Use retries only for transient errors; do not retry corrupted input forever.
- Record structured failure reasons.
- Add dead-letter handling for repeated failures.
- Limit OCR and rendering concurrency based on actual memory/CPU.
- Make long ingestion jobs resumable and visible to administrators.

### API reliability

- Rate-limit user requests and expensive export actions.
- Apply per-user daily token and generation limits.
- Apply institution-wide and global spending limits.
- Add abuse detection and upload quotas.
- Use signed, expiring object-storage links for private assets.
- Encrypt secrets and sensitive stored data as appropriate.
- Maintain audit logs for source approvals, permission changes and exports.

### Observability

Use dashboards and alerts for:

- ingestion queue depth and job age;
- pages processed per minute;
- OCR percentage and OCR failure rate;
- average file size and storage growth;
- duplicate-file and duplicate-chunk rates;
- retrieval latency and recall metrics;
- tokens and estimated cost per request;
- provider quotas, rate-limit errors, failures and latency;
- invalid JSON / citation / asset-ID rate;
- export failures and broken-image rate;
- user feedback and answer-quality reports.

---

## 15. Evaluation: prove that it is accurate before scaling it

Do not judge the system only by whether it produces a fluent answer. Build a small, manually reviewed benchmark for each pilot subject.

### 15.1 Retrieval evaluation

Create questions with known relevant textbook pages and measure:

- Recall@K: did retrieval find the pages that contain the answer?
- Precision@K: how many retrieved passages were actually relevant?
- MRR / nDCG: are the best passages ranked near the top?
- Metadata accuracy: did it retrieve the correct university, regulation, semester and subject?
- Version accuracy: did it use the correct edition/syllabus version?

### 15.2 Answer evaluation

For each benchmark question, have a knowledgeable reviewer identify:

- factual correctness;
- completeness for the requested level;
- citation precision (does the citation support the claim?);
- citation coverage (are substantive claims cited?);
- unsupported statement rate;
- correct abstention when material is missing;
- mathematical/formula correctness;
- correct handling of conflicting sources.

### 15.3 Image evaluation

Measure:

- whether a diagram was included only when relevant;
- whether it came from the correct source/page;
- whether labels are legible;
- whether crop boundaries remove important information;
- whether caption and attribution are correct;
- whether a diagram was omitted when no valid candidate existed.

### 15.4 Token and cost evaluation

Track the median and 95th percentile of:

- input tokens per task;
- output tokens per task;
- embeddings generated per imported book;
- repeated ingestion work avoided;
- cost per useful answer and per generated PDF;
- cache hit rate.

Run comparisons between retrieval settings and model choices. Do not lower the evidence budget until answer correctness and citation quality remain acceptable.

---

## 16. Recommended MVP delivery plan

Build the platform in stages so that the first release is testable and does not require a large infrastructure budget.

### Phase 1 — One subject, approved sources, reliable ingestion

- Django/DRF source and document catalogue.
- Admin approval and licence/permission fields.
- One PDF ingestion path using Celery.
- Native-text extraction with PyMuPDF.
- OCR only for pages with little/no selectable text.
- Extract original images and preserve page/bounding-box metadata.
- Store chunks, metadata and assets.
- Add hashes, resumable jobs and deduplication.

**Exit condition:** Re-ingesting the same file does not duplicate the content; failed jobs resume; all chunks and images have traceable source/page metadata.

### Phase 2 — Searchable knowledge base

- PostgreSQL + pgvector.
- Local or authorized embedding service.
- PostgreSQL full-text search and hybrid ranking.
- University/course/semester filters and access control.
- Retrieval debug view for administrators showing which passages were selected.

**Exit condition:** A benchmark set retrieves the expected pages for the pilot subject at an agreed quality threshold.

### Phase 3 — Grounded AI answer and model gateway

- One provider adapter first, behind the gateway interface.
- Strict JSON schema and server-side validation.
- Source citations and abstention behavior.
- Token budgets and cost telemetry.
- Add a second provider only after routing, fallback and evaluation are working.

**Exit condition:** Unknown source IDs, missing citations and unsupported image IDs are rejected; low-evidence questions abstain rather than fabricate.

### Phase 4 — PDF export with original images

- Deterministic renderer.
- Text, tables, equations, citations and original image assets.
- Asset/permission validation.
- PDF preview and export manifest.
- Automated layout checks.

**Exit condition:** The same validated JSON generates a stable PDF, with no missing or substituted images and traceable references.

### Phase 5 — Load balancing, caching and scale

- Provider quota/capacity tracking and quality-based routing.
- Circuit breakers, retries and queueing.
- Query/retrieval/answer caching with permission-aware cache keys.
- Per-user and institution quotas.
- Load tests, monitoring and spending caps.

**Exit condition:** Load tests show the system respects provider quotas and spending limits, routes around provider failures, and preserves answer quality under concurrency.

---

## 17. Example: one 500-page textbook used by 5,000 students

This example explains the intended architecture; it is not a cost or performance guarantee.

### One-time preparation

1. An administrator registers and approves the textbook source.
2. ExamMate fetches the selected PDF once in a background job.
3. It extracts text and page structure; OCR runs only on scanned pages.
4. It extracts and stores permitted original diagrams and records their page/section relationships.
5. It creates structured chunks and embeddings for unique content.
6. It builds the keyword and vector indexes.
7. It deletes the temporary PDF if the retention policy does not require keeping it.

### Student usage

1. Each of the 5,000 students authenticates and asks a question.
2. ExamMate checks their course and material permissions.
3. It searches the shared index, not the original 500-page PDF.
4. It selects a small evidence pack and relevant image candidates.
5. The gateway chooses an eligible model according to capability, quality, remaining quota, load, latency and cost.
6. The model returns structured content with references and approved asset IDs.
7. The server validates it and the renderer creates the requested output.
8. Repeated common questions may use a permission-aware cached answer.

The expensive document parsing and chunk embedding work is shared. Each student request still has a search cost and usually a generation cost, but it should not require uploading the full book to the model again.

---

## 18. What this architecture cannot guarantee

Be explicit about these limitations:

- It cannot guarantee zero hallucinations. It can detect and prevent many unsupported outputs and abstain when evidence is weak.
- It cannot make every free API unlimited. Provider quotas, rate limits, model access and terms can change. The gateway must read and enforce current provider limits rather than hard-code assumptions.
- It cannot legally reuse every public PDF or GitHub repository. Rights must be assessed source by source, including image redistribution.
- It cannot guarantee an extracted diagram is semantically understood just because it was extracted. Captions, nearby text, OCR, image review and page provenance are needed.
- It cannot produce authoritative official university answers unless the underlying syllabus/materials and answer key are verified by an appropriate institution or reviewer.
- It cannot avoid all per-query token use if a hosted LLM is used for generation. The objective is to minimize tokens and spend them only on relevant evidence and output.

---

## 19. Final architecture decisions

For the first serious version of ExamMate, adopt these defaults:

1. **Selectively ingest approved books.** Maintain a catalogue of URLs, but process only the books/chapters that are approved and useful.
2. **Fetch a source once per version.** Use temporary local/object storage during extraction; delete the full source afterward when retention is unnecessary and allowed.
3. **Extract locally.** Prefer local PDF parsing, OCR only where needed, chunking and local embeddings where practical.
4. **Keep a persistent knowledge index.** Store text chunks and metadata in PostgreSQL, vectors in pgvector, and permitted original images in object storage.
5. **Retrieve with hybrid search.** Filter by access and academic metadata, then rank a small evidence set.
6. **Use a model gateway.** Route by task suitability, quality floor, quota, health, load, latency and cost—not round-robin rotation.
7. **Require evidence-grounded JSON.** Validate schema, source IDs, citations, asset IDs, user permissions and reuse permissions before accepting output.
8. **Render outside the LLM.** Generate PDFs from validated blocks and original assets using a deterministic renderer.
9. **Fail safely.** When evidence, permissions, images or provider capacity are missing, explain the limitation or queue the request instead of inventing content.
10. **Measure everything.** Evaluate retrieval, citations, image relevance, answer accuracy, token use, cost and provider health before increasing the number of users or subjects.

**The core idea:** ExamMate should pay the processing cost for a textbook once, build a searchable and permission-aware representation of it, and share that representation across eligible students. At question time, it should spend tokens only on a small, relevant, verified evidence pack. The AI proposes content and references; the backend verifies them; the renderer produces the final study material.
