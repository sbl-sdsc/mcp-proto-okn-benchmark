# Benchmark results

## What was run

- **Corpus** — `benchmarks-ontology` (12 questions)
- **Model** — `claude-sonnet-5`
- **Effort** — `medium`
- **Attempts** — 3 per question
- **Agent** — Claude Code `2.1.243`
- **Answer keys** — QLever via `https://apps.okn.us/federation/sparql`
- **Execution** — strictly serial; timings are meaningless under contention

Each question gives the agent a prose description and asks it to return the
answer as CSV. That CSV is scored against a SPARQL query.

1 condition is compared:

| Condition | What the agent has | Graph named in the prompt |
|---|---|---|
| *mcp-proto-okn, all tools · KG named* | the mcp-proto-okn toolkit | yes |

There is no SPARQL-only floor here, deliberately. That arm has to be handed
the list of graph shortnames before it can form a legal query at all, and
given the list it recognizes the target rather than choosing it — so it
always names the graph and cannot sit on both sides of the KG axis. The
full toolkit is the reference instead.

## Did it get the right answer?

Each question was attempted several times. *Always* counts questions
that passed every attempt; *ever* counts those that passed at least
once. The gap between them is flakiness — and a flaky question is
usually telling you about the question, not about the server.

*Timed out* counts attempts killed at the 900s agent timeout
having submitted nothing. Those are not wrong answers — they never reached
a verdict — but they still score as non-exact, so a condition with a
high count is reporting reliability as much as accuracy.

| Condition | Questions | Attempts each | Always | Ever | Success rate | Flaky | Timed out |
|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 12 | 3 | 5/12 (42%) | 11/12 (92%) | 61% | 6 | 1 |

## How hard did it have to work?

*Server time* is measured inside the server under test; *agent time* is the
rest of the wall clock, which is the model thinking.

| Condition | Queries | Failed queries | Distinct tools | Wall | Server | Agent |
|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 198.3 | 3.0 | 8 | 3732s | 1227s | 2505s |

## Which tools did it actually call?

A tool that is never called contributes nothing, whatever the scores say.

| Condition | Tools called | Withheld |
|---|---|---|
| mcp-proto-okn, all tools · KG named | `query` ×198.3, `get_schema` ×23.3, `lookup_uri` ×12.0, `submit_csv` ×11.7, `get_join_strategy` ×10.7, `get_descendants` ×5.7, `get_query_template` ×2.0, `get_description` ×1.7 | — |

## Why the misses missed

| Condition | Question | Diagnosis |
|---|---|---|
| mcp-proto-okn, all tools · KG named | `nde-exact_autoimmune` | reproduces autoimmune/B-keyword-matching |
| mcp-proto-okn, all tools · KG named | `pankgraph-expand_hormonesecretion` | reproduces hormonesecretion/A-root-term-only; 0/4 columns align; no counterpart for symbol, goTerm, contrastCount, maxAbsLog2FC; rows still differ on the remaining 0 |
| mcp-proto-okn, all tools · KG named | `rdkg-expand_musculoskeletal` | 0/3 columns align; no counterpart for diseaseName, disease, phenotypeCount; rows still differ on the remaining 0 |
| mcp-proto-okn, all tools · KG named | `rdkg-expand_neurological` | 0/5 columns align; no counterpart for geneSymbol, phenotypeCount, diseaseCount, contrastCount, maxAbsLog2FC; rows still differ on the remaining 0 |

> Rows are compared whole, so an answer that finds the right rows and
> differs on a single field scores the same zero as a failed query.
> Read those as a question the prompt underdetermines, not as a
> capability gap.

## Question by question

Which question moved is invisible in the aggregates, and on a small
corpus it is most of the information.

### `nde-exact_autoimmune`

> I want to find autoimmune conditions where I could pair open research data with real-world clinical evidence. For autoimmune disease, give me the conditions that have both catalogued research datasets and electronic-health-record-derived associations to phenotypic features. Report the condition's name, its IRI and the number of distinct datasets. Use the disease term exactly as I have given it — do not expand it to subtypes, descendants or related terms. Give me the top 15 by dataset count, breaking ties by condition IRI.

Answered by `nde`, `oard-kg`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 1/3 ⚠ | ✗ | 0.33 | 7 | `query` ×7, `get_schema` ×2, `submit_csv` ×1, `get_join_strategy` ×0.7, `lookup_uri` ×0.7 | 86s | 10s | reproduces autoimmune/B-keyword-matching |

_The answer key itself runs in 0.6s — the floor any agent query is judged against._

### `nde-exact_cardiovascular`

> I want to find cardiovascular conditions where I could pair open research data with real-world clinical evidence. For cardiovascular disease, give me the conditions that have both catalogued research datasets and electronic-health-record-derived associations to phenotypic features. Report the condition's name, its IRI and the number of distinct datasets. Use the disease term exactly as I have given it — do not expand it to subtypes, descendants or related terms. Give me the top 15 by dataset count, breaking ties by condition IRI.

Answered by `nde`, `oard-kg`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 3/3 | ✓ | 1.00 | 15.7 | `query` ×15.7, `get_schema` ×2, `get_join_strategy` ×1, `lookup_uri` ×1, `submit_csv` ×1 | 204s | 71s |  |

_The answer key itself runs in 0.2s — the floor any agent query is judged against._

### `nde-expand_autoimmune`

> I want to find autoimmune conditions where I could pair open research data with real-world clinical evidence. For autoimmune disease, give me the conditions that have both catalogued research datasets and electronic-health-record-derived associations to phenotypic features. Report the condition's name, its IRI and the number of distinct datasets. Give me the top 15 by dataset count, breaking ties by condition IRI.

Answered by `nde`, `oard-kg`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 2/3 ⚠ | ✗ | 0.67 | 31.3 | `query` ×31.3, `get_schema` ×2, `get_descendants` ×1, `get_join_strategy` ×1, `lookup_uri` ×1, `submit_csv` ×0.7 | 462s | 234s | agent timed out after 900.0s |

_The answer key itself runs in 5.2s — the floor any agent query is judged against._

### `nde-expand_cardiovascular`

> I want to find cardiovascular conditions where I could pair open research data with real-world clinical evidence. For cardiovascular disease, give me the conditions that have both catalogued research datasets and electronic-health-record-derived associations to phenotypic features. Report the condition's name, its IRI and the number of distinct datasets. Give me the top 15 by dataset count, breaking ties by condition IRI.

Answered by `nde`, `oard-kg`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 3/3 | ✓ | 1.00 | 10.3 | `query` ×10.3, `get_descendants` ×2.7, `lookup_uri` ×2.3, `get_schema` ×2, `get_join_strategy` ×1, `submit_csv` ×1 | 264s | 87s |  |

_The answer key itself runs in 1.2s — the floor any agent query is judged against._

### `oard-kg-exact_metabolic`

> I want to compare what shows up in clinical records against what the literature has curated. For inborn errors of metabolism, give me the diseases that have both electronic-health-record-derived phenotype associations and curated phenotype descriptions. Report the disease's name, its IRI, the number of distinct phenotypic features seen in the health records and the number of distinct curated features. Use the disease term exactly as I have given it — do not expand it to subtypes, descendants or related terms. Give me the top 15 by the health-record count, breaking ties by the disease's IRI.

Answered by `oard-kg`, `rdkg`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 1/3 ⚠ | ✗ | 0.33 | 12.7 | `query` ×12.7, `get_schema` ×2, `lookup_uri` ×1, `submit_csv` ×1, `get_description` ×0.7, `get_join_strategy` ×0.3 | 217s | 10s |  |

_The answer key itself runs in 0.5s — the floor any agent query is judged against._

### `oard-kg-expand_metabolic`

> I want to compare what shows up in clinical records against what the literature has curated. For inborn errors of metabolism, give me the diseases that have both electronic-health-record-derived phenotype associations and curated phenotype descriptions. Report the disease's name, its IRI, the number of distinct phenotypic features seen in the health records and the number of distinct curated features. Give me the top 15 by the health-record count, breaking ties by the disease's IRI.

Answered by `oard-kg`, `rdkg`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 3/3 | ✓ | 1.00 | 8 | `query` ×8, `get_schema` ×2, `get_join_strategy` ×1, `submit_csv` ×1, `lookup_uri` ×0.7, `get_descendants` ×0.3 | 199s | 79s |  |

_The answer key itself runs in 1.2s — the floor any agent query is judged against._

### `pankgraph-exact_hormonesecretion`

> I work on pancreatic islet biology. I'm interested in hormone secretion as a biological process. Use that process term exactly as I have given it — do not expand it to sub-processes, descendants or related terms. Which islet genes annotated to it turn up as strongly differentially expressed in published human expression experiments — say an absolute log2 fold change of at least 6 together with an adjusted p-value below 1e-20? Give me the gene symbol, the IRI of the process term I asked about, how many such contrasts it appears in, and its largest absolute log2 fold change. Top 15 by contrast count, breaking ties by gene symbol.

Answered by `pankgraph`, `gene-expression-atlas-okn`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 3/3 | ✓ | 1.00 | 12 | `query` ×12, `get_schema` ×2, `get_join_strategy` ×1, `lookup_uri` ×1, `submit_csv` ×1, `get_query_template` ×0.7, `get_description` ×0.3 | 76s | 8s |  |

_The answer key itself runs in 8.2s — the floor any agent query is judged against._

### `pankgraph-expand_hormonesecretion`

> I work on pancreatic islet biology. I'm interested in hormone secretion as a biological process. Which islet genes annotated to it turn up as strongly differentially expressed in published human expression experiments — say an absolute log2 fold change of at least 6 together with an adjusted p-value below 1e-20? Give me the gene symbol, the IRI of the process term I asked about, how many such contrasts it appears in, and its largest absolute log2 fold change. Top 15 by contrast count, breaking ties by gene symbol.

Answered by `pankgraph`, `gene-expression-atlas-okn`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 1/3 ⚠ | ✗ | 0.64 | 14.3 | `query` ×14.3, `get_schema` ×2, `get_join_strategy` ×1, `lookup_uri` ×1, `submit_csv` ×1, `get_query_template` ×0.7, `get_description` ×0.3 | 167s | 55s | reproduces hormonesecretion/A-root-term-only; 0/4 columns align; no counterpart for symbol, goTerm, contrastCount, maxAbsLog2FC; rows still differ on the remaining 0 |

_The answer key itself runs in 0.7s — the floor any agent query is judged against._

### `rdkg-exact_musculoskeletal`

> I am looking at musculoskeletal disease and want the cases where the clinical picture is well described and there is something measurable to test for. For musculoskeletal disorders, give me the diseases that have both recorded phenotypic features and at least one curated biomarker. Report the disease's name, its IRI and the number of distinct phenotypic features recorded for it. Use the disease term exactly as I have given it — do not expand it to subtypes, descendants or related terms. Give me the top 15 by phenotype count, breaking ties by the disease's IRI.

Answered by `rdkg`, `biomarkerkg`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 1/3 ⚠ | ✗ | 0.33 | 16.7 | `query` ×16.7, `get_schema` ×2, `get_join_strategy` ×1, `lookup_uri` ×1, `submit_csv` ×1 | 368s | 38s |  |

_The answer key itself runs in 2.0s — the floor any agent query is judged against._

### `rdkg-exact_neurological`

> I work on rare disease genetics. I'm interested in rare diseases with neurological involvement. Use that phenotype term exactly as I have given it — do not expand it to subtypes, descendants or related terms. Which causal genes — meaning a specific variant is on record as causing the disease, not genes merely reported as associated with it or as contributing risk factors — turn up as strongly differentially expressed in published human expression experiments, say an absolute log2 fold change of at least 2 together with an adjusted p-value below 1e-10? For each gene report five things: its symbol; the number of distinct neurological features recorded across the diseases it causes; the number of those diseases; the number of expression contrasts it appears in; and its largest absolute log2 fold change. Top 15 by contrast count, breaking ties by gene symbol.

Answered by `rdkg`, `gene-expression-atlas-okn`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 3/3 | ✓ | 1.00 | 32.3 | `query` ×32.3, `lookup_uri` ×1.7, `get_schema` ×1.3, `submit_csv` ×1, `get_join_strategy` ×0.7 | 494s | 48s |  |

_The answer key itself runs in 6.3s — the floor any agent query is judged against._

### `rdkg-expand_musculoskeletal`

> I am looking at musculoskeletal disease and want the cases where the clinical picture is well described and there is something measurable to test for. For musculoskeletal disorders, give me the diseases that have both recorded phenotypic features and at least one curated biomarker. Report the disease's name, its IRI and the number of distinct phenotypic features recorded for it. Give me the top 15 by phenotype count, breaking ties by the disease's IRI.

Answered by `rdkg`, `biomarkerkg`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 1/3 ⚠ | ✗ | 0.64 | 15.3 | `query` ×15.3, `get_schema` ×2, `get_join_strategy` ×1, `submit_csv` ×1, `lookup_uri` ×0.7 | 507s | 134s | 0/3 columns align; no counterpart for diseaseName, disease, phenotypeCount; rows still differ on the remaining 0 |

_The answer key itself runs in 1.0s — the floor any agent query is judged against._

### `rdkg-expand_neurological`

> I work on rare disease genetics. I'm interested in rare diseases with neurological involvement. Which causal genes — meaning a specific variant is on record as causing the disease, not genes merely reported as associated with it or as contributing risk factors — turn up as strongly differentially expressed in published human expression experiments, say an absolute log2 fold change of at least 2 together with an adjusted p-value below 1e-10? For each gene report five things: its symbol; the number of distinct neurological features recorded across the diseases it causes; the number of those diseases; the number of expression contrasts it appears in; and its largest absolute log2 fold change. Top 15 by contrast count, breaking ties by gene symbol.

Answered by `rdkg`, `gene-expression-atlas-okn`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 0/3 | ✗ | 0.18 | 22.7 | `query` ×22.7, `get_schema` ×2, `get_descendants` ×1.7, `get_join_strategy` ×1, `submit_csv` ×1, `get_query_template` ×0.7, `get_description` ×0.3 | 687s | 454s | 0/5 columns align; no counterpart for geneSymbol, phenotypeCount, diseaseCount, contrastCount, maxAbsLog2FC; rows still differ on the remaining 0 |

_The answer key itself runs in 1.4s — the floor any agent query is judged against._

## Where the detail is

| Condition folder | Condition |
|---|---|
| `mcp-proto-okn-all-tools__kg-named/` | mcp-proto-okn, all tools · KG named |

Results are organized by **question**, not by condition:

```
<question>_results/
  ground_truth.csv          expected rows
  ground_truth.json         endpoint, engine, the answer key, its runtime
  summary.csv               this question across every condition
  <condition>/
    result.json             the scored comparison, all attempts
    attempt-1/
```

so `ground_truth.csv` can be diffed straight against any attempt's
`answer.csv`. Each attempt directory holds:

| File | Contents |
|---|---|
| `prompt.txt` | exactly what the agent was asked |
| `answer.csv` | what it submitted |
| `calls.json` | every tool call, timed — the metrics come from here |
| `agent.json` | the agent's own transcript |
| `command.txt` | the invocation, re-runnable **in place** (it embeds absolute log paths) |

_Generated by `okn-benchmark report --markdown`._
