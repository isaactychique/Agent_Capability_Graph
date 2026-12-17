# Observed results

A content is a different file_sha. A pair is one content and one search label. Use manifest.json to distinguish the full run from a sample.

| Run | Contents | Different labels | Pairs |
|---|---:|---:|---:|
| Published v1 within run scope | 144,698 | 83,376 | 748,264 |
| v2 on exact tags fields only | 144,399 | 80,389 | 747,620 |
| All accepted v2 sources before separator and form rules | 172,667 | 112,200 | 941,374 |
| All v2 keywords | 172,667 | 107,126 | 941,005 |
| Optional strict subset excluding possible lists | 171,061 | 105,543 | 938,756 |

The third row holds accepted segments fixed. It already includes list repair, filtering, whitespace and case processing. The final normalization can also resolve one abbreviation differently across contexts.

Relative to v1, 28,277 contents gained their first usable keyword and 308 lost their last. The net change is +27,969 contents. The exact pair diff contains 559,060 unchanged, 381,945 added and 189,204 removed. A renamed keyword produces both an addition and a removal. The diff is not a count of new concepts.

19,489 contents use nested provider keywords. 19,288 have no other accepted direct keyword source. 2,485 pairs have evidence from at least two field paths.

## Observed forms

Counts in parentheses are distinct contents per base form. Counts can overlap. Base forms have already been trimmed and case-folded. Each row on the right counts each content once.

| Stored keyword | Contributing base forms | Contents |
|---|---|---:|
| ai | ai (4793) / artificial intelligence (7) / 人工智能 (7) / artificial-intelligence (5) | 4,810 |
| kubernetes | kubernetes (2496) / k8s (140) | 2,530 |
| code review | code-review (1467) / code review (63) / codereview (1) | 1,530 |
| ci/cd | ci-cd (915) / cicd (319) / ci/cd (171) / ci cd (1) / ci_cd (1) | 1,404 |
| social media | social-media (933) / social media (65) / social_media (1) | 999 |
| cloud security | cloud-security (729) | 729 |
| project management | project-management (575) / project management (116) / project_management (1) | 692 |
| access control | access-control (637) / access control (9) / access_control (1) | 647 |
| best practices | best-practices (505) / best practices (111) / best_practices (1) | 617 |
| postgresql | postgresql (373) / postgres (242) | 599 |
| deep learning | deep-learning (387) / deep learning (41) / 深度学习 (12) | 440 |
| machine learning | machine-learning (282) / ml (108) / machine learning (44) / 机器学习 (6) | 431 |
| github actions | github-actions (385) / github actions (21) / github_actions (1) | 405 |
| computer vision | computer-vision (265) / computer vision (136) / 计算机视觉 (3) | 404 |
| node.js | nodejs (327) / node-js (30) / node.js (24) | 381 |
| software development | software-development (371) / software development (4) | 375 |
| web search | web-search (244) / web search (8) / websearch (2) | 254 |
| data analysis | data-analysis (139) / 数据分析 (47) / data analysis (29) | 215 |
| text to speech | tts (105) / text-to-speech (49) / text to speech (1) | 121 |
| unit testing | unit-testing (84) / 单元测试 (9) / unit testing (5) | 98 |
| large language model | llm (37) / large-language-model (1) | 38 |
| natural language processing | nlp (15) / natural language processing (8) / natural-language-processing (2) / 自然语言处理 (2) | 19 |
| prompt chain | prompt-chain (4) / prompt chain (1) | 4 |
| container validation | container-validation (1) / 容器验证 (1) | 1 |

## Reasons for losing all v1 keywords

One content can have more than one reason. Raw declarations remain addressable in the metadata snapshot.

| Reason | Contents |
|---|---:|
| external_url | 3 |
| long_label | 285 |
| placeholder | 20 |

## Output inventory

| Table | Rows | Contents |
|---|---:|---:|
| content_keywords.parquet | 941,005 | 172,667 |
| keyword_statistics.parquet | 107,126 | – |
| content_classifications.parquet | 471,897 | 201,969 |
| activation_phrases.parquet | 353,235 | 73,678 |
| capability_evidence.parquet | 57,276 | 38,629 |
| source_fields.parquet | 579,925 | 345,683 |
| transformations.parquet | 1,859,855 | 345,683 |
| pair_changes.parquet | 571,149 | 113,205 |

All 59 automatic integrity checks passed. 21 declarations matched a precautionary pattern and have no exported text. Structural checks cannot establish meaning, intent or successful execution.
