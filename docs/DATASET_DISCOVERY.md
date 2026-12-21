# Dataset discovery: Wolof

*December 2026.* What exists for Wolof (models, text, benchmarks, speech), what we already have,
and what it makes possible for Seeytu-Xamleh.

> Sizes and licenses come from dataset cards, papers and press coverage found by web search.
> They were not all checked on the source pages. **Read each dataset card and license before
> using anything**, especially for commercial use.

## Summary

- **We have no Wolof data yet.** The app has the RAG pipeline, paper search, uploads and a local
  `qwen3:4b`, which is not Wolof-tuned.
- **Wolof-tuned open models now exist, and two families fit our stack directly.**
  - [Oolel](https://huggingface.co/soynade-research/Oolel-v0.1) is tuned for RAG with Wolof,
    English or French context, which is exactly our use case, and is Apache-2.0.
  - [Orange's Wolof-Qwen3](https://huggingface.co/Orange/Wolof-Qwen3-8B-v2610) (0.6B–14B, November
    2026) is the newest, but reported as non-commercial.
- **We can measure Wolof quality without building a benchmark from scratch.** FLORES-200 and
  IrokoBench (AfriMMLU, AfriXNLI) include Wolof. That makes task #2 in
  [TASKS.md](TASKS.md#2-choose-an-llm-that-handles-wolof-well) concrete.
- **Fine-tuning is possible but not needed yet.** There are about 100k French–Wolof sentence pairs
  and Wolof instruction data, but the licenses are mixed and our CPU-only laptop can't train an
  8B model. Try the existing Wolof models first.
- **Speech is a realistic later step.** Open Wolof TTS and ASR data and models exist, so answers
  could be read aloud and questions asked by voice.

## What we have today

| | State |
|---|---|
| Wolof text, translations, glossaries | none |
| Evaluation set | none: no way yet to say whether one model's Wolof is better than another's |
| LLM | `qwen3:4b` on Ollama, general-purpose, weak at Wolof |
| Hardware | CPU-only laptop, 15.5 GB RAM: a 7–8B model at 4-bit quantization (~5 GB) runs, slowly |
| Content sources | academic papers (OpenAlex, arXiv) and uploaded PDFs, almost all in English or French |

The content stays in English or French. Our job is to **explain it in Wolof**, so the most
valuable data is: models that write good Wolof, French/English–Wolof pairs to measure them with,
and terminology for technical words.

## 1. Wolof-capable models

| Model | Base, size | Built for | License | Runs in Ollama? |
|---|---|---|---|---|
| [Oolel-v0.1](https://huggingface.co/soynade-research/Oolel-v0.1) (Soynade Research) | Qwen2.5, ~7–8B | RAG with Wolof/English/French context, EN↔WO translation, Wolof generation | Apache-2.0 | yes, through community GGUFs ([mradermacher](https://huggingface.co/mradermacher/Oolel-v0.1-i1-GGUF), [DevQuasar](https://huggingface.co/DevQuasar/soynade-research.Oolel-v0.1-GGUF/tree/main)) |
| [Oolel-Small-v0.1](https://huggingface.co/soynade-research/Oolel-Small-v0.1/discussions) | smaller sibling | same | check the card | GGUF not confirmed |
| [Orange Wolof-Qwen3](https://huggingface.co/Orange/Wolof-Qwen3-8B-v2610) ([paper](https://arxiv.org/abs/2610.20824)) | Qwen3, 0.6B / … / 8B / 14B | Wolof chat and customer care; SFT + preference tuning + merging | reported **non-commercial**; commercial use by agreement with Orange ([Orange](https://www.orange.com/en/press-release/orange-releases-african-language-ai-models-to-advance-digital-inclusion-in-africa-520346), [TNW](https://thenextweb.com/news/orange-wolof-ai-models-qwen3-hugging-face)) | no GGUF found yet; would need converting |
| [Oolel-Corrector](https://featherless.ai/models/soynade-research/Oolel-Corrector) | 1.5B | normalizes informal Wolof spelling | check the card | n/a |
| NLLB-200 (Meta) | 600M–3.3B | translation, includes Wolof (`wol_Latn`) | CC-BY-NC 4.0 | no (not a chat model) |

**Recommendation:** test **Oolel-v0.1** first. It is the only one built for our exact pattern
(answer from supplied context, in Wolof), its license allows commercial use, and it runs in
Ollama today:

```bash
ollama pull hf.co/mradermacher/Oolel-v0.1-i1-GGUF:Q4_K_M
```

Then compare it with **Orange Wolof-Qwen3-8B**, through a cloud GPU or after converting it to GGUF.
Keep the Orange license in mind if the product is ever commercial.

## 2. Evaluation data: measuring Wolof quality

| Dataset | What it measures | Wolof | License |
|---|---|---|---|
| **FLORES-200** (`wol_Latn`) | translation quality from English/French into Wolof (score with chrF) | ~1,000 devtest sentences, professionally translated | CC-BY-SA 4.0 |
| [IrokoBench](https://aclanthology.org/2025.naacl-long.139/): AfriMMLU, AfriXNLI, AfriMGSM | knowledge, reasoning and maths asked *in* Wolof | yes, human-translated | CC-BY-SA 4.0 |
| [AfroBench](https://aclanthology.org/2025.findings-acl.976.pdf) | 15 tasks, 64 African languages, includes the above | yes | per dataset |
| MAFAND-MT | news translation, French/English pivot | yes | check the card |

Published results show how hard Wolof is for general models. AfroBench finds Wolof, with the
least monolingual data (~5 MB), has the lowest scores among the languages tested. A 2026 preprint
reports AfriMMLU 34.8 and AfriXNLI 52.7 for Wolof ([The African Language Tax](https://arxiv.org/html/2606.24460)).

**What this makes possible.** A small, repeatable eval for task #2, with three parts:

1. **Translation:** 100 FLORES-200 sentences, English → Wolof, scored with chrF.
2. **Comprehension:** 50 AfriXNLI or AfriMMLU items in Wolof.
3. **Our real use case:** 10–15 questions over 2–3 of our own uploaded documents. A Wolof speaker
   rates each answer for fluency and for faithfulness to the source.

Parts 1 and 2 are automatic and cheap to rerun whenever we change the model or prompt. Part 3 is
the one that matters most.

## 3. Parallel and monolingual text

| Dataset | Content | Size | License |
|---|---|---|---|
| [GalsenAI centralized Wolof–French](https://galsen.ai/en/datasets/) | French–Wolof sentence pairs | ~98k pairs | **unspecified**: ask before reuse |
| [SENCORPUS](https://aclanthology.org/2020.lrec-1.341/) | French–Wolof, mixed domains | ~70k pairs | check |
| [galsenai/french-wolof-translation](https://huggingface.co/datasets/galsenai/french-wolof-translation) | French–Wolof, includes Google SMOL data | ~17.8k rows | check |
| English–Wolof SMOL | English–Wolof | ~7.4k pairs | check |
| [dofbi/jolof](https://huggingface.co/datasets/dofbi/jolof) | Wolof–French, for LLM fine-tuning (from the LLACAN dictionary) | — | MIT |
| [soynade-research/Wolof-Non-Standard-Orthography](https://huggingface.co/datasets/soynade-research/Wolof-Non-Standard-Orthography) | informal ↔ standard Wolof, with English, French code-switching | — | CC-BY-SA 4.0 |
| [galsenai/wolof_corpus](https://huggingface.co/datasets/galsenai/wolof_corpus) | monolingual Wolof | — | check |
| [galsenai/ntp_data_for_multilingual](https://huggingface.co/datasets/galsenai/ntp_data_for_multilingual) | pretraining mix, Wolof core + French/English | — | check |

**What this makes possible:**
- **Few-shot examples in the prompt:** a handful of good French → Wolof explanation pairs can
  steer any model's style and terminology. This is cheap and needs no training.
- **Fine-tuning later:** a LoRA adapter on Oolel or a small Qwen3 to explain things the way we
  want. That needs a cloud GPU, clear licenses, and our eval to prove it helps.
- **Informal input:** users will type Wolof the way they text, with French mixed in. The
  non-standard orthography data and Oolel-Corrector are a way to normalize questions before
  retrieval.

## 4. Terminology

Technical content is where Wolof explanations break down. Words like "gradient", "photosynthesis"
or "vector database" have no settled Wolof form.

- **NYU Steinhardt English–Wolof glossaries:** science, maths, chemistry, physics and earth science,
  from elementary to high-school level
  ([elementary science](https://docs.steinhardt.nyu.edu/pdfs/metrocenter/atn293/elescience/elementary_school_science_wolof.pdf),
  [chemistry](https://docs.steinhardt.nyu.edu/pdfs/metrocenter/atn293/chemistry/hs_chemistry_wolof.pdf),
  [physics](https://docs.steinhardt.nyu.edu/pdfs/metrocenter/atn293/physics/hs_physics_wolof.pdf)).
  Many entries are transliterations ("compass" → *busol*) rather than established coinages, and the
  copyright terms aren't stated. Use them as a reference, not as a dataset to redistribute.
- **A 1980 Peace Corps Wolof course** has a 2,500-word general glossary
  ([archive.org](https://archive.org/stream/ERIC_ED226616/ERIC_ED226616_djvu.txt)).
- No dedicated scientific-terminology dataset was found.

**What this makes possible:** a small project glossary (`docs/glossary.csv`: term, Wolof, note),
reviewed by a Wolof speaker and added to the prompt when a term appears in the retrieved passages.
A useful prompt rule: keep the French or English term in brackets after the Wolof explanation
when there's no settled Wolof word. Learners need to recognize the original term anyway.

## 5. Speech (future)

| Resource | Content | License |
|---|---|---|
| [Kallaama](https://openslr.org/151/) | 55 h of Wolof (plus Pulaar and Sereer), agriculture, spontaneous speech, ~13 h checked | conflicting: CC-BY 4.0 on OpenSLR, CC-BY-NC 4.0 in the paper |
| WAXAL-TTS | 235+ h of studio TTS speech across 13 languages, including Wolof ([survey](https://arxiv.org/pdf/2601.09716)) | check |
| ALFFA | first Wolof ASR corpus, ~1.2 h single-speaker TTS subset in [AfricanVoices](https://github.com/neulab/AfricanVoices) | check |
| [galsenai/wolof-audio-data](https://huggingface.co/datasets/galsenai/wolof-audio-data) | ALFFA + FLEURS + Urban Bus Wolof, for ASR | Apache-2.0 |
| [soynade-research/Wolof-ASR-Data](https://huggingface.co/datasets/soynade-research/Wolof-ASR-Data) | ~48k rows; trained Wolof-HuBERT | CC-BY-SA 4.0 |
| [M9and2M/Wolof_ASR_dataset](https://huggingface.co/datasets/M9and2M/Wolof_ASR_dataset) | ALFFA + WAXAL + Wolof TTS bundle | MIT |
| Models | Kiriku-Wolof-TTS (AI Hub Senegal), [Oolel-Voices](https://huggingface.co/Laurentmd5/Oolel-Voices) (TTS with voice cloning) | check |

**What this makes possible:** reading Wolof explanations aloud, and asking questions by voice.
Many Wolof speakers use the language far more in speech than in writing, so audio could matter
more than polished text. It's a separate feature, and should come after text quality is good.

## Next steps

1. **Pull Oolel-v0.1 into Ollama** and point `LLM_MODEL` at it. It's a one-line change for a first
   impression.
2. **Build the three-part eval** from section 2, then run `qwen3:4b`, Oolel and Orange Wolof-Qwen3
   through it (task #2).
3. **Start a reviewed glossary** of the technical terms that come up in the documents we test with.
4. **Ask GalsenAI about the license** of the 98k-pair corpus, if fine-tuning becomes worth it.
5. Revisit speech once text explanations are good.

## Sources

Models: [Oolel-v0.1](https://huggingface.co/soynade-research/Oolel-v0.1) ·
[Oolel GGUF (mradermacher)](https://huggingface.co/mradermacher/Oolel-v0.1-i1-GGUF) ·
[Oolel GGUF (DevQuasar)](https://huggingface.co/DevQuasar/soynade-research.Oolel-v0.1-GGUF/tree/main) ·
[Oolel-lit-gemma](https://featherless.ai/models/soynade-research/oolel-lit-gemma) ·
[Oolel-Corrector](https://featherless.ai/models/soynade-research/Oolel-Corrector) ·
[Orange Wolof-Qwen3-8B](https://huggingface.co/Orange/Wolof-Qwen3-8B-v2610) ·
[Orange Wolof-Qwen3-0.6B](https://huggingface.co/Orange/Wolof-Qwen3-0.6B-v2610) ·
[Wolof-Adapted Open-Weight LMs (paper)](https://arxiv.org/abs/2610.20824) ·
[Orange press release](https://www.orange.com/en/press-release/orange-releases-african-language-ai-models-to-advance-digital-inclusion-in-africa-520346) ·
[TNW](https://thenextweb.com/news/orange-wolof-ai-models-qwen3-hugging-face) ·
[TechAfrica News](https://techafricanews.com/2026/11/18/orange-releases-five-open-weight-ai-models-for-wolof-language/) ·
[Speech LMs for Wolof](https://arxiv.org/pdf/2509.15362)

Benchmarks: [IrokoBench](https://aclanthology.org/2025.naacl-long.139/) ·
[AfroBench](https://aclanthology.org/2025.findings-acl.976.pdf) ·
[The African Language Tax](https://arxiv.org/html/2606.24460) ·
[AfriqueLLM](https://aclanthology.org/2026.acl-long.267.pdf) ·
[Bridging the Gap](https://arxiv.org/pdf/2412.12417)

Text: [GalsenAI datasets](https://galsen.ai/en/datasets/) ·
[galsenai/french-wolof-translation](https://huggingface.co/datasets/galsenai/french-wolof-translation) ·
[galsenai/wolof_corpus](https://huggingface.co/datasets/galsenai/wolof_corpus) ·
[galsenai/ntp_data_for_multilingual](https://huggingface.co/datasets/galsenai/ntp_data_for_multilingual) ·
[dofbi/jolof](https://huggingface.co/datasets/dofbi/jolof) ·
[Wolof-Non-Standard-Orthography](https://huggingface.co/datasets/soynade-research/Wolof-Non-Standard-Orthography) ·
[SENCORPUS](https://aclanthology.org/2020.lrec-1.341/) ·
[MudawanSn](https://arxiv.org/pdf/2609.17539)

Terminology: [NYU elementary science](https://docs.steinhardt.nyu.edu/pdfs/metrocenter/atn293/elescience/elementary_school_science_wolof.pdf) ·
[NYU chemistry](https://docs.steinhardt.nyu.edu/pdfs/metrocenter/atn293/chemistry/hs_chemistry_wolof.pdf) ·
[NYU physics](https://docs.steinhardt.nyu.edu/pdfs/metrocenter/atn293/physics/hs_physics_wolof.pdf) ·
[Peace Corps Wolof course](https://archive.org/stream/ERIC_ED226616/ERIC_ED226616_djvu.txt) ·
[WolBanking77](https://arxiv.org/pdf/2509.19271)

Speech: [Kallaama (OpenSLR)](https://openslr.org/151/) ·
[Kallaama paper](https://arxiv.org/abs/2404.01991) ·
[NLP for Senegalese languages survey](https://arxiv.org/pdf/2601.09716) ·
[ALFFA paper](https://aclanthology.org/L16-1611.pdf) ·
[AfricanVoices](https://github.com/neulab/AfricanVoices) ·
[galsenai/wolof-audio-data](https://huggingface.co/datasets/galsenai/wolof-audio-data) ·
[soynade-research/Wolof-ASR-Data](https://huggingface.co/datasets/soynade-research/Wolof-ASR-Data) ·
[M9and2M/Wolof_ASR_dataset](https://huggingface.co/datasets/M9and2M/Wolof_ASR_dataset) ·
[Oolel-Voices](https://huggingface.co/Laurentmd5/Oolel-Voices)
