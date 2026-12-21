# Tasks

Remaining work for Seeytu-Xamleh, grouped by area. Each task says what to do, what it depends on,
and when it's done. Tick the box when it ships, and link the PR next to it.

Labels: `area:sources` `area:wolof` `area:agents` `area:frontend` `bug` `chore`

- [Wolof](#wolof)
- [Sources](#sources)
- [Frontend](#frontend)
- [Four agents](#four-agents)
- [Bugs and maintenance](#bugs-and-maintenance)

## Wolof

### 1. Explain answers in Wolof

- [ ] Done · `area:wolof`

The core promise of the app: answers explained in Wolof.

**Do**
- Rewrite the system prompt in `backend/src/backend/rag/generator.py` so the answer is explained in Wolof, still grounded only in the retrieved passages and still citing them as `[n]`.
- Keep the original-language answer too (e.g. return `answer` and `answer_wolof`), so terms with no good Wolof equivalent can be checked.
- Show both in the frontend, Wolof first, with a toggle for the original.

**Done when** a question about an uploaded document returns a cited Wolof explanation, and the original is one click away.

Depends on: [#2](#2-choose-an-llm-that-handles-wolof-well).

### 2. Choose an LLM that handles Wolof well

- [ ] Done · `area:wolof`

`qwen3:4b` is fine for testing the flow but weak at Wolof.

**Do**
- Write 10–15 fixed questions over 2–3 sample documents.
- Run them through several candidates (local and Ollama Cloud) and have a Wolof speaker rate fluency and faithfulness to the source.
- Record the results in `docs/` and set the winner as the default `LLM_MODEL` in the README.

Candidates (Oolel-v0.1, Orange Wolof-Qwen3) and a ready-made eval plan (FLORES-200, AfriXNLI/AfriMMLU, our own questions) are in [DATASET_DISCOVERY.md](DATASET_DISCOVERY.md).

**Done when** there's a documented, reasoned default model for Wolof.

### 3. Handle Qwen3 thinking output

- [ ] Done · `area:wolof` `bug`

Qwen3 models "think" before answering. Depending on the Ollama version, `<think>…</think>` can end up in the answer text.

**Do** disable thinking for answer generation (`reasoning=False` on `ChatOllama`) or strip the block in `generator.py`, and add a test with a stubbed response that contains one.

**Done when** no answer shown to users contains reasoning text.

## Sources

### 4. Let users choose sources per question: papers, my documents, or both

- [ ] Done · `area:sources` `area:frontend`

Today a signed-in question searches fetched papers *and* the user's uploads together, and a chat can be pinned to one document. There's no way to say "only my documents" or "only papers".

**Do**
- Add a `scope` parameter (`papers` | `documents` | `all`) to `/api/websearch/ask` and chat messages; map it to a Chroma `where` filter in `rag/retriever.py` (`visibility_filter`).
- Add a small selector to the composer.

**Done when** each scope is covered by a retrieval-visibility test and selectable in the UI.

### 5. Fetch papers for new topics even when something is already stored

- [ ] Done · `area:sources` `bug`

`rag/pipeline.py` only searches OpenAlex/arXiv when retrieval returns *nothing*. Once anything is stored, a question on a brand-new topic is answered from unrelated chunks instead of fetching relevant papers.

**Do** use the retrieval distance: if the best chunk is farther than a threshold (tune it on a few real questions), fetch papers too. Make the threshold configurable.

**Done when** asking about an unrelated topic after uploads triggers a paper search, and a test covers it with a stubbed provider.

### 6. Process large uploads in the background

- [ ] Done · `area:sources` `area:frontend`

`POST /api/documents` extracts, chunks and embeds inside the request. A long PDF can take over a minute on a CPU, and the request can time out.

**Do**
- Add a `status` column to `Document` (`processing` | `ready` | `failed`, plus an error message).
- Return 202 right after validation; embed in a background task with its own DB session.
- Poll `GET /api/documents/{id}` from the frontend until it's ready; only ready documents can be asked about.

**Done when** a 200-page PDF uploads without the request blocking, and failures show their reason in "My documents".

### 7. Make the embedding model download reliable (or switch to Ollama embeddings)

- [ ] Done · `area:sources` `bug`

On the first upload, Chroma downloads its default embedding model (~80 MB) inside the request, with no resume. On a slow connection it times out, and every retry restarts it from zero.

**Options**
1. Switch to Ollama embeddings (`ollama pull all-minilm`, ~46 MB, resumable), using Chroma's Ollama embedding function. Ollama is already required. Existing collections must be re-indexed.
2. Keep the ONNX model but add a `scripts/download_embedding_model.py` that downloads with resume and verifies the checksum, and warm the model at startup.

**Done when** a fresh install on a slow connection can upload without manual steps, and the README says what gets downloaded.

### 8. Move chunking and embedding into a shared ingestion module

- [ ] Done · `area:sources` `chore`

`websearch/chunking.py` and `websearch/embedding.py` are used by both paper search and uploads, but live under `websearch/`. PDF extraction already moved to `rag/pdf.py`.

**Do** move them to `backend/src/backend/ingestion/` (or `rag/`), make paper search and `core/documents` both call one `ingest(document, owner_id=None)`, and update imports and tests.

**Done when** nothing outside `websearch/` imports from `websearch/` except the paper-search API.

### 9. Read scanned PDFs (OCR)

- [ ] Done · `area:sources`

PDFs without a text layer are refused with "probably a scan". Many course handouts in Senegal and the Gambia are scans.

**Do** when extraction yields no text, run OCR (e.g. Tesseract with French and English data) on the page images, behind a config flag since it's slow. This fits best after [#6](#6-process-large-uploads-in-the-background).

**Done when** a scanned handout can be uploaded and asked about.

### 10. Support .docx and plain-text uploads

- [ ] Done · `area:sources`

Only PDF is accepted.

**Do** add extractors for `.docx` and `.txt`/`.md`, dispatch on file signature (not just extension), and update the file picker's `accept` and the size/type messages.

**Done when** each format uploads and is answerable, with a test per format.

## Frontend

### 11. Store chats on the server instead of in the browser

- [ ] Done · `area:frontend`

The backend has a full chats API (`/api/chats`), but `frontend/src/stores/chats.ts` keeps conversations in `localStorage` and calls `/api/websearch/ask` directly. Chats don't follow the user to another browser and are lost if storage is cleared.

**Do** switch the store to `/api/chats` (create, list, send message with `document_id`, rename, delete). Add `document_id`/title to the `Conversation` model so a document-pinned chat stays pinned on the server.

**Done when** a chat started in one browser appears in another after signing in.

### 12. Back the Library with uploads and saved papers

- [ ] Done · `area:frontend` `area:sources`

The Library is derived from sources cited in browser-stored chats.

**Do** build it from the server: the user's uploaded documents plus papers that have been cited in their chats, with filters for each. Depends on: [#11](#11-store-chats-on-the-server-instead-of-in-the-browser).

## Four agents

### 13. Port the four-agent pipeline into the backend

- [ ] Done · `area:agents`

The Scout → Architect → Builder → Publisher pipeline was removed from the working tree in `7dd7c4f` (see `git show 7dd7c4f^:agents.py`, `prompts.py`).

**Do**
- Bring the pipeline and the four prompts into `backend/src/backend/agents/`, calling the LLM through the same Ollama setup as `rag/generator.py`.
- Keep `profile.md` injection.
- Store runs and their outputs per user (DB or files).

**Done when** a run can be started from Python and produces all seven outputs.

### 14. Let the Scout research from the user's sources

- [ ] Done · `area:agents` `area:sources`

The Scout should read the user's uploads and fetched papers before falling back on model knowledge.

**Do** retrieve top chunks for the topic with `visibility_filter(user_id=...)` and include them, cited, in the Scout's context. Later agents inherit them through its brief.

Depends on: [#13](#13-port-the-four-agent-pipeline-into-the-backend).

### 15. API to start an agent run and stream its progress

- [ ] Done · `area:agents`

**Do** add endpoints to start a run for a topic, list runs, read one run's outputs, and stream progress (WebSocket or SSE), with retry from the failed agent.

Depends on: [#13](#13-port-the-four-agent-pipeline-into-the-backend).

### 16. Learning paths view for agent runs

- [ ] Done · `area:agents` `area:frontend`

`frontend/src/views/LearningPathsView.vue` is a placeholder.

**Do** start a run from a topic, show live progress per agent, and render the outputs (research brief, learning path, project spec, LinkedIn post, Substack article, Notion reference) with copy buttons and the "Verify before publishing" block.

Depends on: [#15](#15-api-to-start-an-agent-run-and-stream-its-progress).

### 17. Option to write the Publisher's drafts in Wolof

- [ ] Done · `area:agents` `area:wolof`

**Do** add a language option (Wolof or English) to agent runs and pass it to the Publisher prompt.

Depends on: [#13](#13-port-the-four-agent-pipeline-into-the-backend) and [#2](#2-choose-an-llm-that-handles-wolof-well).

### 18. Update or remove the old root tests/

- [ ] Done · `area:agents` `chore`

`tests/` at the repo root tests the previous four-agent app (`agents`, `runstore`, `textutil`, …) and can't run.

**Do** port the tests that still apply into `backend/tests/` along with the pipeline, and delete the rest.

## Bugs and maintenance

### 19. Failed login returns 200 instead of 401

- [ ] Done · `bug`

`POST /users/login` in `core/auth/endpoints/user.py` returns `{"error": "Invalid username or password"}` with status 200 on bad credentials. Clients have to inspect the body to notice.

**Do** raise `HTTPException(401)` instead, update the frontend's login error handling, and add a test. Also fail fast at startup when `SECRET_KEY` is missing.

### 20. Repository cleanup

- [ ] Done · `chore`

- `backend/README.md` is empty; `backend/pyproject.toml` still has the placeholder description.
- `docs/IMPLEMENTATION_PLAN.md` describes the old app.
- Add CI running `uv run pytest` and `npm run typecheck`.
