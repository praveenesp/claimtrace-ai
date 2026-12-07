# AI Engineer application materials

Replace placeholders with verified details. Keep skill names you can explain, and retain brackets until you can substantiate a result. The project belongs in the personal projects section.

## One-page ATS resume

**[Full Name]**<br>
[City, country] | [Phone] | [Email] | [LinkedIn URL] | [GitHub URL]

### Summary

Healthcare professional transitioning to AI engineering, with [verified years] of experience in [healthcare function]. Built ClaimTrace, a synthetic claims denial review application that combines Python APIs, payer-scoped search, human review, and reproducible retrieval evaluation. Seeking applied AI engineering work that benefits from healthcare operations knowledge.

### Technical skills

Python, FastAPI, Pydantic, SQL, SQLite FTS5, React, TypeScript, Git, Docker, CI, information retrieval, BM25, grounding, structured model outputs, and AI evaluation. Add cloud services, embeddings, vector databases, and agent frameworks only when supported by hands-on work.

### Professional experience

**[Actual Position], [Employer]** | [Dates]

- [Action verb] [actual process or deliverable] using [method/tool] to address [business problem], resulting in [verified outcome].
- [Action verb] [actual cross-functional contribution], achieving [verified outcome].

### Personal projects

**ClaimTrace** | [Repository URL] | [Date]

- Built a FastAPI and React workbench with payer-filtered SQLite FTS5 retrieval to surface synthetic denial evidence, finding the expected policy for 8 of 8 positive benchmark queries.
- Implemented reviewer-only decisions and persistent review history to support human verification, with [measured workflow result after timed testing].
- Added an abstention path and versioned corpus fingerprint to make missing evidence and stale results visible, abstaining on 2 of 2 negative fixture queries.

### Education and certifications

[Degree], [Institution] | [Date]<br>
[Earned certification], [Issuer] | [Date]

## Two-page ATS resume

Use a single column with the same contact block and summary. Aim for one page if the evidence fits. For a two-page version, expand experience first and use the following layout.

### Page 1

**[Full Name]**<br>
[City, country] | [Phone] | [Email] | [LinkedIn URL] | [GitHub URL]

**Summary**<br>
Healthcare professional with [verified tenure] in [domain]. Experienced in [actual workflows], with a personal AI engineering project implementing evidence retrieval, model output validation, and human review. Interested in applied AI roles focused on dependable workflows and measurable evaluation.

**Skills**<br>
Languages and APIs: Python, TypeScript, SQL, FastAPI, Pydantic.<br>
Application engineering: React, Git, Docker, CI, [verified cloud services].<br>
Applied AI: BM25, retrieval evaluation, citation grounding, structured model output.<br>
Healthcare: [actual terminology and workflows].

**Experience**<br>
[Actual current title], [Employer] | [Dates]<br>
[Evidence-based bullet on process ownership]<br>
[Evidence-based bullet on operational or analytical work]<br>
[Evidence-based bullet on collaboration or delivery]<br>

[Earlier title], [Employer] | [Dates]<br>
[Two or three evidence-based bullets on work performed]

### Page 2

**Selected Personal Project**<br>
ClaimTrace | [Repository URL] | [Date]

- Developed a local-first React and FastAPI review workflow to connect synthetic denials with policy excerpts, retrieving a relevant policy at rank one for 8 of 8 positive queries.
- Implemented role-protected review writes, fixture seeding, and persistent SQLite storage to support review traceability, verified by [relevant tested outcome].
- Added optional structured-output reranking with candidate-ID validation and fallback to protect source integrity, with [live model evaluation result when measured].
- Packaged locked dependencies, a Docker image and CI checks to reproduce the evaluation workflow, with [verified CI result].

**Education**<br>
[Degree], [Institution] | [Date]<br>

**Certifications**<br>
[Earned credential], [Issuer] | [Date]

## LinkedIn and recruiter copy

**Headline**<br>
Healthcare Operations | Applied AI Engineering Portfolio | Python, FastAPI, Evidence Retrieval and Evaluation

**About**<br>
I work in healthcare and am building toward an applied AI engineering role. I’m interested in the points where an AI result has to support a real operational decision, especially when users need a clear source and a way to escalate uncertainty.

My personal project, ClaimTrace, uses synthetic claims to demonstrate payer-scoped policy retrieval, review history, and a reproducible evaluation baseline. I’m developing my experience across Python APIs, retrieval, frontend integration, and deployment through this work.

I’d welcome conversations about AI engineering roles where healthcare domain knowledge and dependable software both matter.

**GitHub description**<br>
Synthetic healthcare claims denial workbench with payer-scoped retrieval, source citations, and reviewer decisions.

**Recruiter introduction**<br>
Hi [Name], I’m a healthcare professional transitioning to applied AI engineering. I built ClaimTrace to demonstrate Python API development, grounded retrieval, and review workflows on synthetic data. I’d welcome a conversation about [role] and how my experience in [verified domain] could contribute. [Portfolio URL]

**60-second introduction**<br>
My background is in healthcare, where I’ve worked on [actual workflow]. That experience made me interested in how AI can support operational decisions when a person still has to verify the result. I built ClaimTrace as a personal project using fictional payers and claims. An analyst selects a denial, gets a payer-specific policy excerpt, and can see when the system lacks evidence. A reviewer records the outcome. I built the workflow with FastAPI, React, and SQLite full-text search, then wrote tests for permissions and a small benchmark for ranking and abstention. I’m looking for an AI engineering role where I can combine what I know about healthcare operations with API engineering, evaluation, and dependable application design.
