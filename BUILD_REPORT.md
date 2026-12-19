# IssueMatch build report

IssueMatch takes a skill profile and suggests up to five real GitHub issues. The included snapshot has 1,454 tasks from 712 repositories. Of those, 833 had a good first issue label when collected. No account, API key, LLM or embedding service is required to try it locally.

## Build order and study guide

I checked data availability first. I built the historical features alongside collection, compared ranking methods, then connected the simplest working ranker to the app. This is the order I recommend for studying the project.

| Step | Open | What to check |
| --- | --- | --- |
| 1. Collect | 01_data_collection.ipynb, pipeline/collect.py, pipeline/history.sql | Why 26 searches produce 2,600 rows but only 2,364 distinct issues. Compare the live sample with the historical event table. |
| 2. Clean | 02_preprocessing.ipynb, pipeline/prepare.py | Keep open, unassigned, unlocked tasks with recent updates and a recognized skill. Inspect rejected labels and the effect of duplicate IDs. |
| 3. Explore | 03_eda.ipynb | Compare repository coverage by skill. An issue can be years old even if somebody updated it yesterday. |
| 4. Create the target | 04_feature_engineering.ipynb | Pick one observation time per issue. Find its most recent open or closed state. Count only comments already present when building features. |
| 5. Read skills | 05_skill_extraction.ipynb, issuematch/skills.py | Split the alias file, prefer longer names, preserve C++ and C#, and let users correct the suggestions. |
| 6. Rank | 06_recommendation_system.ipynb, issuematch/recommend.py | Compute the weighted alternative by hand. Check how the first five positions change when another person starts a task. |
| 7. Train | 07_modeling.ipynb | Separate development, validation and test dates. Compare a project rate with logistic regression, random forest and XGBoost. |
| 8. Choose the ranker | 08_ranking_evaluation.ipynb | Compare recency, TF-IDF and the weighted alternative on the same skill searches. Simulate repeated searches. |
| 9. Evaluate the forecast | 09_activity_evaluation.ipynb | Check probability error, calibration and project overlap. Decide whether to display the estimate. |
| 10. Serve and test | app.py, issuematch/activity.py, static/, tests/test_project.py | Trace a request from the browser through FastAPI to rank(). Test filters, consent, shared activity, deletion and expired records. |

## Why the site uses TF-IDF

The index includes each title twice, a short description and normalized skill tokens. A query needs a matching skill. We take the highest cosine similarity across the selected skills, subtract a small penalty for other visitors’ recent activity and return at most two results from one repository. The score orders tasks. It does not estimate the user's chance of completing one.

The comparison pooled 92 issue and skill pairs from eight single-skill searches. I graded them from their titles and excerpts during development. These are AI-assisted judgments. No independent human panel or student pilot has validated them. The same sample helped choose the ranking method.

| Method | Precision@5 | nDCG@5 |
| --- | ---: | ---: |
| Most recently updated | 0.425 | 0.601 |
| TF-IDF | 0.650 | 0.853 |
| TF-IDF with coverage and freshness | 0.625 | 0.808 |

Precision counts direct matches among five results. nDCG gives more credit for strong results near the top. Generic Python queries were weak, with just one direct match in five. FastAPI and pandas each had five. The small sample makes these useful debugging cases, not estimates of user satisfaction.

The exposure simulation used 12 identical searches for Python, SQL and FastAPI. The number of distinct recommendations rose from 5 to 17. The most frequent issue still appeared 12 times. A penalty helps spread attention but cannot reserve an issue.

## Why the classifier stays offline

The public archive contained inconsistent author affiliation information. For [pandas issue 59698](https://github.com/pandas-dev/pandas/issues/59698), archived comments had a constant affiliation even though the [GitHub comment records](https://api.github.com/repos/pandas-dev/pandas/issues/59698/comments) differed. I changed the target to a measurable event.

**Target.** Within seven days of an observation, did someone other than the issue author comment after previously pushing to the same repository? The push must precede that comment in the archive. Exclude accounts ending in [bot]. A prior push is evidence of project activity. It cannot establish that a maintainer responded personally.

The [ClickHouse GitHub events dataset](https://clickhouse.com/demos/explore-github-with-clickhouse-powered-real-time-analytics) supplied 144,468 event records from 24 repositories. The query considered pushes from October 2024 and issues opened January through September 2025. Deduplication, chronology checks, open status and complete follow-up left 23,312 eligible observations. The selected ages were 1, 3, 7, 14 and 30 days. The archive may omit events. A missing comment can create a false negative.

Training ended before June 24. Validation ran from July 1 to August 24. September was held back. Seven-day gaps prevent outcomes from crossing split boundaries. Predictors include age, comment counts, days since the last comment, weekday and project. The model files contain the fitted XGBoost model and input column order.

| Validation method | Brier score, lower is better | Average precision, higher is better |
| --- | ---: | ---: |
| Smoothed project rate | 0.04497 | 0.0849 |
| Logistic regression | 0.04276 | 0.1429 |
| Random forest | 0.04256 | 0.1538 |
| XGBoost | 0.04230 | 0.1549 |

September contained 91 positives among 1,595 observations. XGBoost scored 0.05134 versus 0.05457 for the baseline, a 5.93% relative reduction in mean squared probability error. Average precision rose from 0.0905 to 0.1519. Some higher predictions were overconfident. Only 18 of the current 1,454 issues belong to training repositories. Before exposing a forecast, collect recent windows from those repositories and test again on later dates and unseen projects.

## Checks completed

- Reproduced the rankings and the holdout results on Python 3.13.12 with NumPy 2.5.5, pandas 3.1.2, scikit-learn 1.10.0 and XGBoost 3.4.1. The dependency files allow a range of versions. The logistic regression validation score varied slightly across environments.
- Executed all nine notebooks with saved outputs and inspected six charts.
- Tested 40 constructed parser examples. All matched after tuning on these examples. They are regression checks. A real résumé produced 29 suggestions, which still need user review.
- Passed eleven automated tests covering public issue collection, path masking, extraction, uploads, filters, profile import, dismissal, activity and ranking.
- Tested two storage paths, SQLite and an isolated temporary PostgreSQL 18 instance. Verified the public profile lookup using a public GitHub account.
- Tested desktop and phone-width layouts in Chromium. Uploaded a PDF, changed focus, saved and dismissed issues, restored them, shared feedback, started work, revoked consent and tested an empty search.
- Ran 100 warm in-process FastAPI requests with five concurrent workers. Local p95 was about 61 ms. The test process used about 191 MiB at the end. Hosting latency and cold starts are unmeasured.
- Graphify traced the ranking function to the API and tests. Its code scan excluded notebook cells and SQL, which were checked by execution.

## What remains

The project runs locally. No repository was published, no cloud database was connected and no external deployment was made. The free Render blueprint is included. The app uses the last successful data snapshot. Public availability can change before the next refresh. Hosted demos should accept text lists until PDF processing has separate resource limits.

For a first pilot, ask a small group to find an issue and explain their first step within five minutes. Compare with sorting by update time. One week later ask how many reproduced a problem, ran a test or drafted a change. Keep those outcomes separate from clicks.
