# Benchmark results

## What was run

- **Corpus** — `benchmarks-single` (12 questions)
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

*Timed out* counts attempts killed at the agent timeout
having submitted nothing. Those are not wrong answers — they never reached
a verdict — but they still score as non-exact, so a condition with a
high count is reporting reliability as much as accuracy.

| Condition | Questions | Attempts each | Always | Ever | Success rate | Flaky | Timed out |
|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 12 | 3 | 10/12 (83%) | 12/12 (100%) | 92% | 2 | — |

## How hard did it have to work?

*Server time* is measured inside the server under test; *agent time* is the
rest of the wall clock, which is the model thinking.

| Condition | Queries | Failed queries | Distinct tools | Wall | Server | Agent |
|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 61.3 | 0.0 | 8 | 719s | 211s | 508s |

## Which tools did it actually call?

A tool that is never called contributes nothing, whatever the scores say.

| Condition | Tools called | Withheld |
|---|---|---|
| mcp-proto-okn, all tools · KG named | `query` ×61.3, `get_schema` ×12.3, `submit_csv` ×12.3, `get_descendants` ×2.7, `lookup_uri` ×2.3, `get_query_template` ×2.0, `get_description` ×0.3, `get_join_strategy` ×0.3 | — |

## Why the misses missed

| Condition | Question | Diagnosis |
|---|---|---|
| mcp-proto-okn, all tools · KG named | `pankgraph_single` | 0/4 columns align; no counterpart for symbol, gene, log2fc, adj_p; rows still differ on the remaining 0 |
| mcp-proto-okn, all tools · KG named | `rdkg_single` | 0/3 columns align; no counterpart for diseaseName, phenotypeCount, disease; rows still differ on the remaining 0 |

> Rows are compared whole, so an answer that finds the right rows and
> differs on a single field scores the same zero as a failed query.
> Read those as a question the prompt underdetermines, not as a
> capability gap.

## Question by question

Which question moved is invisible in the aggregates, and on a small
corpus it is most of the information.

### `biobricks-aopwiki_single`

> List all adverse outcome pathways that record 2,3,7,8-tetrachlorodibenzo-p-dioxin (TCDD) as a stressor and that also record at least one adverse outcome, with one row per pathway-and-outcome pair. Return pathway title, adverse outcome title, and pathway IRI, ordered alphabetically by pathway title, then by adverse outcome title, then by pathway IRI to break ties.

Answered by `biobricks-aopwiki`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 3/3 | ✓ | 1.00 | 8.3 | `query` ×8.3, `get_schema` ×1, `submit_csv` ×1 | 56s | 5s |  |

_The answer key itself runs in 0.8s — the floor any agent query is judged against._

### `biomarkerkg_single`

> List every biomarker recorded as diagnostic for cirrhosis of the liver — as opposed to indicating risk of developing it, its prognosis, or its ongoing status — and for which an anatomical source of the assayed sample is recorded. Return biomarker IRI, biomarker name, and specimen name for all matches, one row per biomarker-and-specimen pair, ordered alphabetically by specimen name, then by biomarker name, then by biomarker IRI to break ties.

Answered by `biomarkerkg`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 3/3 | ✗ | 1.00 | 2 | `query` ×2, `get_schema` ×1, `submit_csv` ×1 | 32s | 2s |  |

_The answer key itself runs in 0.4s — the floor any agent query is judged against._

### `digcfdekg_single`

> Find the human genes linked to the trait type 2 diabetes mellitus and return the top 10 by descending association weight, the numeric score attached to each gene-to-trait association. Return gene symbol, gene IRI, and weight, breaking ties alphabetically by gene symbol and then by gene IRI.

Answered by `digcfdekg`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 3/3 | ✓ | 1.00 | 4 | `query` ×4, `get_schema` ×1, `submit_csv` ×1 | 98s | 72s |  |

_The answer key itself runs in 0.3s — the floor any agent query is judged against._

### `gene-expression-atlas-okn_single`

> For the study with accession E-GEOD-54456, take the differential expression results of that study's assays and keep the genes recorded as up-regulated with an adjusted p-value at or below 0.05. Return gene symbol, gene IRI, log2 fold change, and adjusted p-value for the top 10 by descending log2 fold change, then alphabetically by gene symbol, then by gene IRI, then by ascending adjusted p-value.

Answered by `gene-expression-atlas-okn`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 3/3 | ✓ | 1.00 | 4.7 | `query` ×4.7, `get_query_template` ×1, `get_schema` ×1, `submit_csv` ×1 | 45s | 18s |  |

_The answer key itself runs in 0.6s — the floor any agent query is judged against._

### `ncipidkg_single`

> List all protein-to-protein relationships whose annotated biological process is protein SUMOylation. Return source protein symbol, target protein symbol, and the number of supporting evidence records recorded for that relationship. A few pairs are described by more than one statement record; those records carry the same evidence count, so list each source/target pair once with that count — neither repeating the pair nor adding the counts together. Order by descending evidence count, then alphabetically by source protein symbol, then by target protein symbol.

Answered by `ncipidkg`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 3/3 | ✓ | 1.00 | 3.7 | `query` ×3.7, `submit_csv` ×1.3, `get_schema` ×1, `lookup_uri` ×0.3 | 38s | 3s |  |

_The answer key itself runs in 0.3s — the floor any agent query is judged against._

### `nde_single`

> Counting cardiovascular disease together with every condition below it in the subclass hierarchy at any depth, list the conditions that dataset records are tagged with as a studied health condition, and the number of distinct dataset records tagged with each. Return condition name, condition IRI, and dataset count for the top 20 by descending dataset count, breaking ties by ascending condition name and then ascending condition IRI.

Answered by `nde`, `ubergraph`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 3/3 | ✓ | 1.00 | 8 | `query` ×8, `get_descendants` ×2.7, `lookup_uri` ×2, `get_schema` ×1.3, `submit_csv` ×1 | 195s | 73s |  |

_The answer key itself runs in 0.5s — the floor any agent query is judged against._

### `oard-kg_single`

> Return the top 10 phenotypic features associated with Marfan syndrome, where "associated" means the disease and the phenotype are the two ends of a recorded association whose supporting study reports a log odds ratio. Return phenotype IRI, phenotype name, log odds ratio, and the sample size behind that log odds ratio, ranked by descending log odds ratio, then alphabetically by phenotype name, then by phenotype IRI to break ties.

Answered by `oard-kg`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 3/3 | ✓ | 1.00 | 1.7 | `query` ×1.7, `get_schema` ×1, `submit_csv` ×1 | 21s | 2s |  |

_The answer key itself runs in 0.6s — the floor any agent query is judged against._

### `pankgraph_single`

> Find the genes recorded as up-regulated in type 1 diabetes in pancreatic beta cells whose adjusted p-value is at or below 0.05. Return gene symbol, gene IRI, log2 fold change, and adjusted p-value for the top 10 by descending log2 fold change, breaking ties by gene symbol and then by gene IRI.

Answered by `pankgraph`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 2/3 ⚠ | ✗ | 0.67 | 5.7 | `query` ×5.7, `get_query_template` ×1, `get_schema` ×1, `submit_csv` ×1 | 37s | 4s | 0/4 columns align; no counterpart for symbol, gene, log2fc, adj_p; rows still differ on the remaining 0 |

_The answer key itself runs in 0.5s — the floor any agent query is judged against._

### `prokn_single`

> Return the 10 proteins that carry the most distinct annotated natural sequence variants recorded as causing Alzheimer's disease. Return the protein IRI and that variant count, ordered by descending variant count, then by protein IRI to break ties.

Answered by `prokn`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 3/3 | ✓ | 1.00 | 8 | `query` ×8, `get_schema` ×1, `submit_csv` ×1, `get_join_strategy` ×0.3 | 46s | 6s |  |

_The answer key itself runs in 0.3s — the floor any agent query is judged against._

### `rdkg_single`

> Among rare diseases recorded as having mitochondrial inheritance and listing sensorineural hearing impairment among their phenotypes, return the 10 with the largest number of distinct phenotype terms attached to them. Return disease name, that phenotype count, and disease IRI, ordered by descending phenotype count, then alphabetically by disease name, then by disease IRI to break ties.

Answered by `rdkg`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 1/3 ⚠ | ✗ | 0.93 | 3.3 | `query` ×3.3, `get_schema` ×1, `submit_csv` ×1 | 26s | 3s | 0/3 columns align; no counterpart for diseaseName, phenotypeCount, disease; rows still differ on the remaining 0 |

_The answer key itself runs in 0.4s — the floor any agent query is judged against._

### `spoke-genelab_single`

> The study with accession OSD-244 contains several assays that compare a spaceflight group against a ground-control group. Use the one in which all other experimental factors are the same for both groups: setting aside the spaceflight and ground-control labels themselves, neither group may carry any factor that the other does not. In that assay spaceflight must be the first group, so a positive log2 fold change means higher in spaceflight than in ground control. Take its model-organism genes whose differential expression has an adjusted p-value at or below 0.05, and return gene symbol, gene IRI, log2 fold change and adjusted p-value for the top 10 by descending log2 fold change, breaking ties by ascending gene symbol and then ascending gene IRI.

Answered by `spoke-genelab`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 3/3 | ✓ | 1.00 | 6.3 | `query` ×6.3, `get_schema` ×1, `submit_csv` ×1, `get_description` ×0.3 | 73s | 7s |  |

_The answer key itself runs in 0.7s — the floor any agent query is judged against._

### `spoke-okn_single`

> Among places in New Mexico with a recorded total population of at least 5,000, return the 10 with the highest age-adjusted prevalence of chronic obstructive pulmonary disease, reported as a percentage. Return place name, state name, age-adjusted prevalence, total population, and place IRI, ordered by descending prevalence, then alphabetically by place name, then by place IRI to break ties. Take the place and state names from the prevalence record itself, not from the place's own label; the two disagree, and the record's form omits the census-designation suffix.

Answered by `spoke-okn`.

Every column is a **per-attempt average**: *Exact* counts attempts that matched, and *Order*, *F1*, *Queries*, *Tools*, *Wall* and *Server* are means over the same attempts. *Order* ticks only if every attempt matched.

| Condition | Exact | Order | F1 | Queries | Tools called | Wall | Server | Notes |
|---|---|---|---|---|---|---|---|---|
| mcp-proto-okn, all tools · KG named | 3/3 | ✓ | 1.00 | 5.7 | `query` ×5.7, `get_schema` ×1, `submit_csv` ×1 | 52s | 17s |  |

_The answer key itself runs in 3.2s — the floor any agent query is judged against._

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
