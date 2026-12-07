# ClaimTrace interview guide

## Five-minute explanation

**Minute 1.** Explain who searches for policy evidence and why a wrong payer match wastes review time. State that data and claims are synthetic.

**Minute 2.** Show CT-1042. Follow the API through Pydantic, case validation, SQLite, payer filtering, and ranking. Point out the stable policy ID and verbatim citation.

**Minute 3.** Switch to CT-1045. Discuss why a missing policy triggers escalation and how the API restricts disposition writes to a reviewer. Show the persisted review history.

**Minute 4.** Run evaluation. Explain how 8/8 positive and 2/2 negative fixture results were measured. Describe how sparse distractors limit the inference and how you would build a better holdout set.

**Minute 5.** Explain the optional reranker, structured IDs and validated fallback. Discuss deployment, privacy, and the conditions that would justify PostgreSQL, hybrid retrieval, or background jobs.

## Technical walkthrough

Start with `app.py` and its lifespan function. Open the migration and JSON fixtures to show how policy data enters the index. Trace the authorization dependency and the route that accepts the case ID. In `evidence.py`, show how the corpus fingerprint invalidates cached lexical results. Examine the FTS expression and parameter bindings, then follow the evidence response into `main.tsx`. Finally, open the test that switches roles, records a review, restarts the application, and verifies the stored result. Use the evaluation harness to distinguish direct SQLite performance from UI and API latency.

## Questions and answers

1. **What does a context manager do?** It defines setup and cleanup around a block. The SQLite connection helper commits or rolls back through the connection context and closes the connection in a finally block, including when a handler raises.
2. **Why load fixtures during initialization?** It gives startup a deterministic, repeatable source of policy data. The index rebuild is transactional, which keeps the policy table and search index consistent if ingestion fails.
3. **When is a Python thread useful?** Threads can overlap I/O waits. CPU-heavy Python work generally needs processes or native code that releases the GIL. FastAPI uses its thread pool for the synchronous handlers.
4. **How do type hints help?** They communicate expected types and help tooling detect mismatches. Pydantic does the runtime validation at the API boundary.
5. **What belongs in an exception handler?** Catch failures with a defined recovery path. The model client falls back on network and schema failures. Unexpected programming errors should remain visible in testing and logs.
6. **How would you detect overfitting?** Compare performance across training or tuning data and a representative holdout. In ClaimTrace, repeated tuning on ten fixtures would make those queries unsuitable as independent evidence.
7. **What is leakage?** Information from the evaluation target enters the retrieval configuration or tuning data. Examples include embedding expected IDs in queries or choosing rules after inspecting all holdout failures.
8. **When is accuracy misleading?** Class imbalance can hide failure on rare events. An always-abstain system can look good on negative-heavy data, so report retrieval and abstention separately.
9. **Explain precision and recall.** Precision measures how much retrieved evidence is relevant. Recall measures how much of the known relevant evidence was retrieved. At a fixed K, define how short result lists count.
10. **What does F1 measure?** The harmonic mean of precision and recall. Since it penalizes a low value on either axis, it can summarize a binary match decision when both are important.
11. **What is gradient descent?** It updates trainable parameters using derivatives of the loss. An inference-only integration like ClaimTrace uses a pre-trained model without updating weights.
12. **What does attention compute?** It scores relationships among token representations, commonly using query and key dot products. The normalized scores weight value vectors to construct context-aware outputs.
13. **What is an embedding?** A numeric representation trained so meaningful examples can be close under a similarity measure. Semantic retrieval can match synonyms even when the words differ.
14. **Compare cosine similarity and dot product.** Cosine normalizes by magnitude. With unit-length vectors the measures rank identically. Check how the embedding model was trained before selecting a distance function.
15. **What is approximate nearest-neighbor search?** A vector index trades some recall for fewer comparisons. Choose parameters by measuring both ANN recall and application quality under the real filter workload.
16. **What does BM25 do?** BM25 rewards matching terms and gives a larger contribution to rarer terms. It also accounts for document length and limits the effect of repeated occurrences.
17. **Why choose SQLite FTS5?** The benchmark fits into one machine and runs without extra services. The same database stores review state and supports deterministic retrieval for comparison with future variants.
18. **Why filter by payer?** Identical denial reasons can map to different policy requirements. Enforce the payer in retrieval before evidence reaches a model or user.
19. **When would hybrid retrieval help?** A lexical system can miss paraphrases or vocabulary variation. Run lexical and semantic retrieval independently, combine rankings, and compare held-out recall and wrong-payer error rates.
20. **What is reciprocal rank fusion?** It combines result lists using positions, typically by summing inverse discounted ranks. Rank-based fusion avoids directly comparing heterogeneous similarity scores.
21. **How does a cross-encoder differ from a bi-encoder?** A cross-encoder reads the query and candidate together, which models their interactions at a higher inference cost. A bi-encoder calculates reusable candidate vectors.
22. **What is retrieval-augmented generation?** A generation system retrieves external evidence and includes it in the model input. ClaimTrace uses retrieval for an extractive workflow and optionally gives candidate excerpts to a reranker.
23. **Where can hallucinations occur?** Models can fabricate citations, infer unsupported facts, or misunderstand a correct passage. Allowing a model only to reorder known IDs removes free-form answers from this path.
24. **How do you test grounding?** Check that each displayed quote matches its stored source and evaluate whether the source answers the question. Test wrong IDs and opposite evidence as well as straightforward cases.
25. **What does structured output guarantee?** A schema can constrain representation, depending on the model interface. A perfectly shaped response can still contain an unknown ID or duplicate, so application validation remains needed.
26. **What is tool calling?** A model proposes arguments for a named function. Application code validates those arguments, enforces permissions and decides whether to run the operation.
27. **Why avoid multiple agents in this workflow?** The steps have fixed dependencies and a human owns the review decision. An orchestrated agent loop would require stronger budgets and testing without clear workflow benefit.
28. **How do you test a prompt change?** Version the prompt, pin an evaluation set and compare baseline performance, latency, cost and failure categories. Include adversarial and ordinary examples.
29. **What is context management?** Select and order the inputs that the model needs under a token budget. Use relevant excerpts and source IDs instead of sending the whole corpus.
30. **What would you do about prompt injection?** Treat retrieved content as untrusted data and constrain model capabilities. Validate outputs and keep authorization at the API. A text instruction cannot add a candidate or write a review.
31. **What is dependency injection in FastAPI?** Dependencies are called to produce reusable request-scoped inputs. The identity dependency parses credentials and provides a role to protected endpoints.
32. **What is the difference between 401 and 403?** A 401 indicates the request needs valid authentication. A 403 indicates the authenticated role lacks permission, such as an analyst trying to save a review.
33. **Why use 409 for review before analysis?** The JSON may be valid while the current workflow state prevents the operation. The client can resolve the conflict by obtaining evidence analysis.
34. **Why bind SQL parameters?** Binding treats user values as data rather than interpolating them into SQL. FTS has its own query grammar, so the app also restricts terms before composing that expression.
35. **Where should transactions start and end?** Cover a business operation’s dependent database changes in one transaction. Avoid holding a write transaction while a slow external request runs.
36. **How would you handle retried review submissions?** Give each client action an idempotency key and enforce uniqueness in the database. Return the prior outcome for a matching retry and reject attempts to reuse the key for different content.
37. **What invalidates the current cache?** The fingerprint includes fixture bytes and the lexical retrieval version. A production version should also include policy versions, relevant runtime configuration, and the algorithm or prompt version.
38. **Why would you migrate from SQLite?** A single local database is convenient, but sustained concurrent writes or multiple independently scheduled instances need shared storage and operational tools. Measure lock contention and app concurrency before moving.
39. **What is authentication versus authorization?** Authentication establishes identity. Authorization determines whether that identity may perform an operation. The reviewer role is enforced by the backend even if someone bypasses the UI.
40. **What belongs in a healthcare audit record?** Use event time, actor identity, action, decision, case reference, and an immutable evidence version. Restrict access to audit trails because even metadata can be sensitive.
41. **How should secrets be handled?** Load them from the deployment’s secret manager, rotate them, and scope model access. Keep them out of repository history, container layers, browser code, and application logs.
42. **Can this demo claim HIPAA compliance?** No. Using synthetic data controls what the demo handles. Actual compliance requires organizational safeguards, appropriate agreements, operational controls, and verification.
43. **Would you use FHIR for claims?** FHIR provides resources such as Claim and ExplanationOfBenefit that can support standardized exchange. Validate mappings and payer-specific extensions before integrating a real system.
44. **Why use a multi-stage build?** It compiles the frontend with Node and runs the result in a smaller Python image. Build dependencies and the frontend package tree stay out of the final runtime image.
45. **What does an app health check prove?** It proves the tested endpoint can respond and access prerequisites checked by that endpoint. Run functional smoke tests as well to verify role-aware behavior.
46. **How do you monitor an LLM workflow?** Record versioned quality checks, timeouts, fallback rates, latency, usage, and cost. Log minimal metadata and avoid sending claim data in telemetry.
47. **How would you measure latency?** Measure retrieval, model calls, and end-to-end requests separately. Report p50 and p95 with sample size and concurrency. Include warm and cold behavior.
48. **How would you reduce model cost?** Start with lexical retrieval, call the model only where ranking ambiguity matters, cap candidate size, and monitor usage against an evaluation set to detect quality loss.
49. **A correct payer policy fails to appear. What do you check?** Verify fixture ingestion and payer labels first. Check tokenization, stemming and the AND match. Then reproduce with a gold label and test a relaxed query or semantic alternative.
50. **The reviewer UI saved a decision twice. What do you check?** Compare request logs and audit IDs, look for client retries and duplicate button submissions, and add idempotency where retries are legitimate.
51. **A benchmark shows high recall and bad user outcomes. Why?** The benchmark might omit outdated policies, wrong geography, short ambiguous reasons or silent workflow failures. Review error clusters with domain experts and extend held-out queries.
52. **Describe a technical trade-off you made.** Explain the constraint, alternatives, evidence and migration trigger. For example, the one-instance synthetic demo benefits from SQLite while a growing reviewer fleet would justify measuring lock pressure and adopting PostgreSQL.
53. **Tell me about a mistake you corrected.** Use a real project example. Explain what you observed, how you verified the cause, what changed, and how you tested the fix. Use the actual checks and avoid inventing outcomes.
54. **How would you assess value for a claims team?** Compare review time and correct evidence selection versus manual lookup using paired synthetic cases. Record escalations and erroneous decisions alongside speed.
55. **What would your first production change be?** Establish authentication with per-user identities and review the data boundary with stakeholders. Then prioritize immutable evidence provenance, access logging, and realistic evaluation before broadening the corpus.

## Follow-ups to practice

- If an authorized model returns a valid permutation with a poor ranking, how would you choose between accepting it and falling back?
- How would you prove payer constraints remain intact after switching to hybrid retrieval?
- How would you write a reproducible migration test using a populated database from the previous version?
- What dataset would convince you that abstention reduces errors without overwhelming reviewers?
- How would you link a reviewer decision to the exact version of a policy excerpt?
