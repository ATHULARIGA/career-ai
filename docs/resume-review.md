# Resume Review scoring, version 2.1

## What the numbers mean

The full report, offline review and role comparison use the same scoring code. Editor comparisons use the same rules on the two text drafts. A saved PDF retains its measured page data. Historical text and uncompiled LaTeX have no page geometry.

| Measure | Interpretation |
| --- | --- |
| Keyword coverage | Share of distinct skill and qualification groups mentioned. Alternatives count once. Time requirements are excluded. |
| Job match | Share of requirements supported by work, project or qualification evidence. Required items weigh two and preferred items weigh one. A skill listed in isolation earns no work credit. |
| Overall | Weighted mean of ten dimensions on a 0–10 scale. Active weights and the rubric version are stored with each report. |
| ATS readability | An estimate based on extractable text, contact details, sections and layout risks. A vendor's hiring decision cannot be inferred from it. |

Base weights are impact 20%, alignment 20%, skills 12%, ATS readability 9%, quantification 8%, projects 8%, clarity 8%, keywords 6%, formatting 5% and action verbs 4%. Entry-level reviews emphasize projects. Senior reviews emphasize impact and scope of responsibility. Company tier adjusts emphasis by three percentage points. Region can affect advice about units or dates. It never affects a score.

A job description takes precedence over a role profile. If there is no usable target, the overall score excludes alignment and keywords. The existing percentage fields show zero in that case and the report explains the missing target. The person reviewing a result can inspect the JSON export for the source wording, supporting line, optional flag and mention for each requirement.

The AI ranks numbered examples and chooses a coaching topic. The app retrieves the quotations from the current résumé, normalizing wrapped lines. It derives scores independently and only suggests source-based wording edits. Invalid responses trigger a retry within a time budget. If there is no usable response, the action plan and report identify the rules-based review.

## Retrieval and evidence

The versioned occupational library in [knowledge.py](../services/resume/knowledge.py) covers 19 role families. Each record links to its [O*NET occupation](https://www.onetonline.org/) and contains ResuMate's own English search terms, examples of task patterns and coaching advice. The library also references [Amazon recruiter guidance](https://www.aboutamazon.com/news/workplace/amazon-job-application-resume-writing-tips), [technical recruiter guidance](https://www.sweresume.app/resume-review/) and [MIT career guidance](https://capd.mit.edu/resources/resumes-writing-about-your-skills/). These sources inform the rubric. They do not provide applicant facts, certify the scores or endorse the product.

1. Select guidance from the target role, or use distinctive posting terms if the title is unfamiliar. Fall back to general guidance for sparse inputs.
2. Build an in-memory BM25 index of this résumé's work and project examples. Retrieve a relevant direct quote for a requirement or look up task descriptions that could demonstrate it. For instance, building charts can demonstrate visualization skills. It cannot demonstrate use of Tableau.
3. Check for an affirmative action and object in the same example before awarding task credit. The JSON report records the evidence, matched phrase, retrieval method and occupational link. The ranking weight orders passages within a document. It is not a probability. An inferred task earns no literal keyword credit.
4. When embeddings are available, query the signed-in user's résumé index. The upload route filters by source ID before taking the top four passages. It rechecks each passage against the submitted text to reject stale versions. For long documents the prompt prioritizes retrieved passages and job terms before limiting examples to 40. The model chooses example IDs and coaching topics. Only locally resolved quotations enter the report.
5. If the provider fails, the local review still computes all scores and retrieves occupational evidence. The `resume_review` field on `/healthz` tests one task and one unsupported mention once per process. It does not call or test an external provider.

When editing retrieval rules, increment the knowledge version, preserve the source links and add at least one expected match and a nearby negative case. Keep any real review data outside the repository.

## Reproduce the checks

Run these commands from the repository root using the project's Python environment.

```sh
python -m pytest -q tests/resume/test_review_logic.py tests/resume/test_review_benchmark.py tests/core/test_rag_pipeline.py tests/resume/test_review_rag.py
python -m scripts.benchmark_resume_review
python -m scripts.eval_resume_rag --json
```

The 12 fictional cases check expected match percentages, coverage, broad score ranges, selected ordering and excerpt integrity. They are developer-authored regression checks. Their passing rate does not measure agreement with recruiters.

The RAG suite checks 19 fictional role examples against exact supporting sentences and 76 controls covering isolated keywords, unrelated work, denials and hypothetical statements. Two directional comparisons paraphrase the published recruiter examples above. These checks run in pytest. All 19 citations, 76 controls and two preferences passed for version 2.1. These curated cases do not establish accuracy on unseen résumés.

## External ranking comparison

For an independent comparison, obtain the [Vanetik and Kogan dataset](https://github.com/NataliaVanetik/vacancy-resume-matching-dataset) at revision `7ee8f043c6e31ee94cb67f5e60b069901b533adf` in a private directory. Run the following locally. The script parses DOCX text, processes the public labels without network access and prints aggregate results only.

```sh
python -m scripts.eval_resume_rankings /path/to/vacancy-resume-matching-dataset
```

The [study](https://www.mdpi.com/2078-2489/14/8/468) asks two annotators guided by an HR specialist to order five vacancies for each of 30 candidates. It measures relative job suitability, a different task from grading résumé quality. Two lists contain invalid permutations and are excluded. Each valid list contributes ten comparisons. Ties earn half a point, and ties at the top divide the credit.

| Comparison | Pairs | Agreement | First choice agreement |
| --- | ---: | ---: | ---: |
| Version 2.1 requirement coverage vs. annotators | 580 | 47.33% | 24.66% |
| Word frequency cosine vs. annotators | 580 | 63.62% | 36.21% |
| One annotator vs. the other | 280 | 56.79% | 17.86% |

The requirement score performed poorly as a vacancy ranking model, below the word overlap baseline. Use it only to explain which stated requirements have supporting evidence. Avoid interpreting it as the probability of an interview. This small software-focused comparison has been used for diagnostics and should be supplemented by an unseen set before drawing conclusions about future releases.

## Independent review

Generate an unscored worksheet for each reviewer. The command refuses to overwrite existing files.

```sh
python -m scripts.benchmark_resume_review --worksheet /tmp/resume-review.csv
```

1. Give each reviewer the worksheet without the benchmark results. Keep the case IDs unchanged. Use a pseudonym in the reviewer column.
2. Rate overall quality from 0 to 10 for the specified role and level. Consider clarity, ownership, outcomes, relevant work and how easy the evidence is to find. A 0 means there is no usable evidence, 5 means some relevant work with material gaps and 10 means strong, specific evidence throughout.
3. Rate demonstrated job match from 0 to 100. Count each alternative group once, weigh required items twice as heavily as preferred ones and distinguish listed skills from applied work.
4. Combine the worksheets into a single CSV with a single header. Keep one row per reviewer per case and at least one rating for every case. Prefer multiple independent reviewers and examine disagreements.
5. Run the comparison below. It averages reviewers within each case, reports mean absolute error on both scales and measures pairwise ordering agreement on overall scores. It excludes human ties and counts model ties as disagreements.

```sh
python -m scripts.benchmark_resume_review --ratings /tmp/completed-reviews.csv
```

## Boundaries

A supported claim means the résumé contains evidence for it. The review cannot verify whether the claim is true. The phrase and role dictionaries mainly cover English and can miss unusual wording, implicit skills or unfamiliar occupations. Duration matching is conservative about overlapping jobs and year-only dates. PDF coordinates can be approximate for rotated pages and embedded fonts. Scans without selectable text need conversion before review. The system does not perform OCR.

Before claiming accuracy on real applications, evaluate a separate, consented and de-identified set across job families, seniority levels and document layouts. Keep it separate from cases used to tune the rules and inspect false matches and missed requirements by group.
