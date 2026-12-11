# Seeytu-Xamleh

*Wolof: "explore and teach."* **Explore. Learn. Publish.**

Seeytu-Xamleh helps you understand a subject in Wolof and turn what you learn into a plan and
content.

**Bring in sources** in two ways:

- **Search papers.** Seeytu-Xamleh finds open-access papers on OpenAlex and arXiv and reads them.
- **Upload your documents.** Add your own PDFs: a course handout, a report, a paper you already
  have.

**Then use them:**

- **Ask questions, get answers in Wolof.** Answers come from your sources, cite the passages they
  used, and are explained in Wolof. The original-language answer stays available.
- **Run the four agents on a topic.** 🔍 **The Scout** researches it, starting from your sources,
  📐 **The Architect** designs a project-based learning path, 🔨 **The Builder** specifies a
  portfolio-worthy capstone, and ✍️ **The Publisher** drafts a LinkedIn post, a Substack article
  and a Notion reference doc. You choose whether the drafts are written in Wolof or in English.

> **Status: early work in progress.**
>
> | Part | State |
> |---|---|
> | Accounts, login, chats | working |
> | Paper search (OpenAlex, arXiv) with full-text PDF extraction | working, but slow |
> | Retrieval pipeline (chunk, embed, retrieve, cited answer) | working |
> | Document upload (PDF) and asking about one document | working |
> | Wolof explanations | not built |
> | Four-agent pipeline | worked in the previous version; being ported into the new backend and Vue frontend |
>
> See [Roadmap](#roadmap).

## How it works

### Sources and questions

```
 paper search (OpenAlex, arXiv) ─┐
                                 ├─► extract text ─► clean + chunk ─► embed ─► ChromaDB
 your uploaded PDFs ─────────────┘                                              │
                                                                                │
 question ─► retrieve the most relevant chunks ◄────────────────────────────────┘
                        │
                        ▼
                 LLM (Ollama) ─► answer citing its passages ─► explained in Wolof
```

Both sources go through the same chunking, embedding and retrieval code. Only the step that gets
the text differs.

**Paper search is the slow path.** A question that your stored sources don't cover means
downloading and parsing PDFs, within the providers' rate limits. Uploads skip that step. Keeping the
vector store on disk (see the roadmap) means each paper is fetched only once.

### The four agents

```
topic ──► 🔍 Scout ──► 📐 Architect ──► 🔨 Builder ──► ✍️ Publisher
            │          research brief   learning path   project spec   LinkedIn post
            │                                                          Substack article
            └── retrieves from your papers and uploads first           Notion reference
```

Each agent gets the outputs of every agent before it. Only the Scout gets your sources; later
agents inherit them through its brief, so the same text isn't sent four times.

Every draft ends with a **Verify before publishing** block listing the claims the model is least
sure about. The models have no live web access during a run, so version numbers, URLs and company
examples can be confidently wrong. Read that block before anything goes out under your name.

## Stack

| Part | Tech |
|---|---|
| Backend | Python 3.14, FastAPI, SQLAlchemy (SQLite), managed with `uv` |
| RAG | ChromaDB (vector store + default embeddings), LangChain + `langchain-ollama`, `pypdfium2` for PDF text |
| Paper sources | OpenAlex, arXiv |
| LLM | Ollama, local or Ollama Cloud |
| Auth | JWT (`pyjwt`), Argon2 password hashing (`pwdlib`) |
| Frontend | Vue 3, Vite, TypeScript, Pinia, Vue Router |

## Quickstart

### 1. Backend

Create `backend/.env`:

```bash
SECRET_KEY=change-me              # signs login tokens
LLM_MODEL=llama3.1:8b             # any model your Ollama can serve
OLLAMA_BASE_URL=http://localhost:11434
# For Ollama Cloud instead of a local daemon:
# OLLAMA_BASE_URL=https://ollama.com
# OLLAMA_API_KEY=...

# Optional
# DATABASE_URL=...                # defaults to SQLite at backend/data/seytu-khamleh.db
# CHROMA_PATH=...                 # vector store folder; defaults to backend/data/chroma
# MAX_UPLOAD_MB=20                # largest PDF accepted
# SEARCH_PROVIDERS=openalex,arxiv # which paper sources to search
# OPENALEX_API_KEY=...
# OPENALEX_EMAIL=...              # OpenAlex's "polite pool": fewer rate limits
```

Then:

```bash
cd backend
uv sync
uv run fastapi dev src/backend/main.py      # http://localhost:8000, API docs at /docs
```

Check that the LLM is reachable:

```bash
uv run python scripts/check_ollama.py
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev                                  # http://localhost:5173
```

Vite proxies `/api` and `/users` to the backend, so you don't need to set up CORS. Use
`BACKEND_URL=http://host:port npm run dev` to point it at a different backend.

### Cloud or local models

Cloud models (Ollama Cloud) are much faster. On a CPU-only laptop, the previous version measured
about 44 tokens/sec in the cloud against about 3.5 tokens/sec locally: roughly 2.5 minutes for a
full four-agent run in the cloud, and over an hour locally.

> **Cloud mode sends data off your machine.** Your questions, passages retrieved from your
> documents, and `profile.md` all go to Ollama's servers. Local mode sends nothing. Don't upload
> documents you wouldn't share with a third party when using a cloud model.

## Make it yours

[profile.md](profile.md) describes who you are: your background, skills and writing voice. It is
added to every agent's prompt, and it is the biggest lever on how much the Publisher's drafts sound
like you. Edit it first.

## API

| Method | Path | What it does |
|---|---|---|
| `POST` | `/users/register` | create an account |
| `POST` | `/users/login` | get a bearer token |
| `GET` `POST` | `/api/chats` | list / create your chats |
| `GET` `PATCH` `DELETE` | `/api/chats/{id}` | read / rename / delete a chat |
| `POST` | `/api/chats/{id}/messages` | ask a question in a chat; the answer and its sources are stored |
| `POST` | `/api/documents` | upload a PDF (multipart, field `file`); returns once it's searchable |
| `GET` | `/api/documents` | list your documents |
| `GET` `DELETE` | `/api/documents/{id}` | read / delete one, with its embedded text |
| `GET` | `/api/websearch/ask` | ask a question without a chat; signed in, it also searches your uploads, or only `document_id`. Fetches papers if nothing relevant is stored yet |
| `GET` | `/api/websearch/search/{provider}` | search one provider (`openalex`, `arxiv`) and ingest the results |

Questions in `/api/chats/{id}/messages` take the same optional `document_id`. Uploaded documents
are only ever retrieved for their owner.

Planned:
- a source choice on questions: papers only, your documents only, or both
- starting a four-agent run and following its progress

## Project layout

```
backend/src/backend/
  main.py              FastAPI app, routers, table creation
  core/auth/           users, registration, login, JWT
  core/chats/          conversations and stored question/answer exchanges
  db/database.py       SQLAlchemy engine and sessions
  rag/
    store.py           the shared ChromaDB collection
    retriever.py       top-k similarity search
    generator.py       prompt + LLM call → answer with numbered citations
    pipeline.py        question → retrieve → generate (shared by /ask and chats)
    pdf.py             PDF text extraction (uploads and papers)
  core/documents/      uploads: validation, chunk + embed, list, delete
  websearch/
    services.py        paper providers and PDF download
    chunking.py        text cleaning and chunking (source-agnostic)
    embedding.py       chunk + upsert into ChromaDB
frontend/src/          Vue app: sign-in, chats, conversation view, library, learning paths
profile.md             your profile, injected into the agent prompts
tests/                 tests for the previous four-agent version
```

The previous four-agent app (`run.py`, `agents.py`, `prompts.py`, `server.py`, `static/` and
others) was removed from the working tree in commit `7dd7c4f`. To read it or bring it back:

```bash
git show 7dd7c4f^:agents.py                       # read one file
git checkout 7dd7c4f^ -- agents.py prompts.py     # restore files
```

## Roadmap

The detailed task list, with what to do and when each task is done, is in
[docs/TASKS.md](docs/TASKS.md).

**Sources**

- [x] Paper search (OpenAlex, arXiv) with full-text PDF extraction
- [x] Chunking, embedding, retrieval, cited answer generation
- [x] **Document upload**: PDF in, text extracted with `pypdfium2`, chunked and embedded, tagged
      with the owner's user ID; a "My documents" page to upload, list, delete and ask about them
- [x] Persistent ChromaDB, so embeddings survive restarts and papers are fetched once
- [x] Uploaded documents are only ever retrieved for their owner; a chat can be about one document
- [ ] Source choice per question (papers only, documents only, or both)
- [ ] Move chunking and embedding out of `websearch/` into a shared ingestion module
- [ ] Scanned PDFs (OCR), and more formats (docx, plain text)
- [ ] Process large uploads in the background instead of inside the request
- [ ] Library view listing uploaded documents and saved papers

**Wolof**

- [ ] Generation prompt rewritten to explain answers in Wolof, keeping the original-language answer
- [ ] Choose a model that handles Wolof well, by comparing candidates on the same questions
- [ ] Language option for the Publisher's drafts (Wolof or English)

**Four agents**

- [ ] Port the pipeline and the four prompts into `backend/src/backend/agents/`, calling the LLM
      through the same Ollama setup as the RAG code
- [ ] Give the Scout the user's sources through the retriever
- [ ] Endpoints to start a run and stream its progress
- [ ] Learning paths view in the Vue frontend showing runs and their outputs
- [ ] Bring the old tests in `tests/` up to date with the new layout

**Done**

- [x] Accounts and login
- [x] Chats stored per user
- [x] Vue frontend

## Known limitations

- **Uploads are processed inside the request.** A long PDF can take a minute to embed on a CPU.
- **Scanned PDFs are refused.** They have no text layer, and there's no OCR yet.
- **Paper search only runs when nothing visible is stored.** Once you have uploads, a general
  question is answered from them and the stored papers, not from a fresh search.
- **Paper search is slow:** downloading and parsing PDFs, plus the providers' rate limits.
- **Answers aren't checked.** The model is told to answer only from the retrieved passages and to
  say so when it can't. Even so, check the cited passages before you rely on an answer.
- Wolof support in open LLMs is limited. Expect to compare several models before answer quality
  is acceptable.

## Tests

```bash
cd backend
uv run pytest
```

The tests in the root `tests/` folder belong to the previous four-agent version and won't run until
it is ported.
