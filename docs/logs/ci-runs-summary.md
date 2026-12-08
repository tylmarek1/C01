# CI run excerpts (GitHub Actions, `.github/workflows/ci.yml`)

Exported 2026-12-05 (runs up to the v4.2.3 tag), appended 2026-12-07/08 up to the v4.2.7 tag (run 48049505026) and the final-submission commit f2e4461 (run 48051596838) with `gh run view <id> --log`, because GitHub deletes Actions logs after 90 days. Each block: run id, commit, trigger, result, and the summary lines of the backend (pytest on PostgreSQL 16) and frontend (`npm ci`, build, lint) jobs. Full logs: `https://github.com/tylmarek1/C01/actions/runs/<id>` while they last.

*(Note 2026-12-08: from 47718827563 on, the frontend and docs lines condense the job output (build time, lint count, docs-job result) rather than quoting log lines verbatim; the backend pytest lines are verbatim. The blocks under "Appended 2026-12-08" at the end were fetched the same way and are verbatim except the docs line, since `gen-code-reference.py --check` prints nothing on success.)*

## 41367706826 — first CI run (PR #96, R-02 treatment)

`9dd250d chore/cp1-risk-treatments pull_request success 2026-11-02T00:32:36Z`

```
frontend | added 431 packages, and audited 432 packages in 7s
frontend | ✓ built in 627ms
backend | 498 passed, 2 warnings in 270.48s (0:04:30)
```

## 41369115145 — tag v4.1.2 (C07–C08 reporting baseline)

`d80ddfd v4.1.2 push success 2026-11-02T00:48:19Z`

```
backend | 498 passed, 2 warnings in 291.63s (0:04:51)
frontend | added 431 packages, and audited 432 packages in 8s
frontend | ✓ built in 657ms
```

## 46301567301 — C09 PR #102 at 86184cb (first of the two red runs; second: 47525017906)

`86184cb feat/c09-cancel-cutoff pull_request failure 2026-11-29T19:33:30Z`

```
backend | FAILED tests/test_audit_log_api.py::test_a_status_change_outside_a_request_is_audited_without_an_actor - ValueError: not enough values to unpack (expected 2, got 0)
backend | 1 failed, 514 passed, 2 warnings in 219.53s (0:03:39)
frontend | added 431 packages, and audited 432 packages in 4s
frontend | ✓ built in 562ms
```

## 46303668984 — C09 release candidate 9ae1d79 (PR #102)

`9ae1d79 feat/c09-cancel-cutoff pull_request success 2026-11-29T19:56:26Z`

```
frontend | added 431 packages, and audited 432 packages in 6s
frontend | ✓ built in 646ms
backend | 515 passed, 2 warnings in 240.89s (0:04:00)
```

## 46387164703 — main after PR #102 (C09 merged)

`2d1dcab main push success 2026-11-30T09:04:33Z`

```
frontend | added 431 packages, and audited 432 packages in 3s
frontend | ✓ built in 399ms
backend | 516 passed, 2 warnings in 298.05s (0:04:58)
```

## 47518759969 — tag v4.2.0

`07f6d49 v4.2.0 push success 2026-12-05T12:16:27Z`

```
backend | 516 passed, 2 warnings in 215.24s (0:03:35)
frontend | added 431 packages, and audited 432 packages in 6s
frontend | ✓ built in 498ms
frontend | shell: /usr/bin/bash -e {0}
frontend | ##[endgroup]
frontend | 
frontend | > frontend@4.2.0 lint
frontend | > oxlint
frontend | 
frontend | ##[warning]src/components/ui/button.tsx:80:18: Fast refresh only works when a file only exports components. Use a new file to share constants or functions between components.
```

## 47518843023 — main after PR #105 (R-07)

`d1823b4 main push success 2026-12-05T12:17:24Z`

```
backend | 520 passed, 2 warnings in 279.70s (0:04:39)
frontend | added 431 packages, and audited 432 packages in 6s
frontend | ✓ built in 656ms
frontend | shell: /usr/bin/bash -e {0}
frontend | ##[endgroup]
frontend | 
frontend | > frontend@4.2.0 lint
frontend | > oxlint
frontend | 
frontend | ##[warning]src/components/ui/badge.tsx:48:17: Fast refresh only works when a file only exports components. Use a new file to share constants or functions between components.
```

## 47521165386 — tag v4.2.1

`3318a8c v4.2.1 push success 2026-12-05T12:43:23Z`

```
backend | 520 passed, 2 warnings in 282.00s (0:04:41)
frontend | added 431 packages, and audited 432 packages in 4s
frontend | ✓ built in 450ms
frontend | shell: /usr/bin/bash -e {0}
frontend | ##[endgroup]
frontend | 
frontend | > frontend@4.2.0 lint
frontend | > oxlint
frontend | 
frontend | ##[warning]src/components/ui/button.tsx:80:18: Fast refresh only works when a file only exports components. Use a new file to share constants or functions between components.
```

## 47525017906 — PR #108, first push 70025c8 (the audit-listener defect, second occurrence)

`70025c8 fix/one-clock-per-comparison pull_request failure 2026-12-05T13:26:25Z`

```
backend | FAILED tests/test_audit_log_api.py::test_a_status_change_outside_a_request_is_audited_without_an_actor - ValueError: not enough values to unpack (expected 2, got 0)
backend | 1 failed, 521 passed, 2 warnings in 324.45s (0:05:24)
frontend | added 431 packages, and audited 432 packages in 5s
frontend | ✓ built in 552ms
```

## 47525844032 — PR #108 at 9de0b7a (audit fix)

`9de0b7a fix/one-clock-per-comparison pull_request success 2026-12-05T13:35:37Z`

```
frontend | added 431 packages, and audited 432 packages in 4s
frontend | ✓ built in 685ms
backend | 523 passed, 2 warnings in 296.60s (0:04:56)
```

## 47526423083 — PR #108 at 61835cf (release candidate v4.2.2)

`61835cf fix/one-clock-per-comparison pull_request success 2026-12-05T13:42:05Z`

```
backend | 523 passed, 2 warnings in 243.07s (0:04:03)
frontend | added 431 packages, and audited 432 packages in 4s
frontend | ^[[32m✓ built in 577ms^[[39m
```

## 47526898147 — tag v4.2.2

`c8395cd v4.2.2 push success 2026-12-05T13:47:22Z`

```
frontend | added 431 packages, and audited 432 packages in 7s
frontend | ^[[32m✓ built in 663ms^[[39m
backend | 523 passed, 2 warnings in 223.27s (0:03:43)
```

## 47526893273 — main after PR #108

`c8395cd main push success 2026-12-05T13:47:18Z`

```
backend | 523 passed, 2 warnings in 296.13s (0:04:56)
frontend | added 431 packages, and audited 432 packages in 3s
frontend | ^[[32m✓ built in 452ms^[[39m
```

## 47528023235 — PR #109 at 35848d7 (CR-01a, release candidate v4.2.3)

`35848d7 fix/reschedule-cutoff pull_request success 2026-12-05T14:00:08Z`

```
backend | 526 passed, 2 warnings in 297.86s (0:04:57)
frontend | added 431 packages, and audited 432 packages in 5s
frontend | ^[[32m✓ built in 432ms^[[39m
```

## 47529237420 — tag v4.2.3

`7f21029 v4.2.3 push success 2026-12-05T14:12:49Z`

```
backend | 526 passed, 2 warnings in 287.37s (0:04:47)
frontend | added 431 packages, and audited 432 packages in 5s
frontend | ^[[32m✓ built in 440ms^[[39m
```

## 47529231765 — main after PR #109

`7f21029 main push success 2026-12-05T14:12:46Z`

```
frontend | added 431 packages, and audited 432 packages in 6s
frontend | ^[[32m✓ built in 518ms^[[39m
backend | 526 passed, 2 warnings in 299.53s (0:04:59)
```


## 47718827563 — PR #116 at 4f661be (code-audit fixes, release candidate v4.2.4)

`4f661be fix/audit-findings pull_request success 2026-12-06T23:52:55Z`

```
backend | 558 passed, 2 warnings in 234.54s (0:03:54)
frontend | build + lint green; docs job (gen-code-reference.py --check) green
```

## 47719899687 — tag v4.2.4

`587e9aa v4.2.4 push success 2026-12-07T00:03:51Z`

```
backend | 558 passed, 2 warnings in 303.63s (0:05:03)
frontend | ✓ built in 623ms; lint: Found 6 warnings and 0 errors (only-export-components)
docs | gen-code-reference.py --check green
```


## 47921838757 — PR #122 at ab2bf6d (release-candidate commit of v4.2.5; logged 2026-12-08)

`ab2bf6d pull_request success 2026-12-07T21:20:52Z`

```
backend | 561 passed, 2 warnings in 297.31s (0:04:57)
frontend | ✓ built in 672ms; lint: Found 6 warnings and 0 errors
```

## 47924737044 — PR #122 at e2c2dfe (concurrent-session fixes, release candidate v4.2.5)

`e2c2dfe fix/c12-sim-findings pull_request success 2026-12-07T21:36:04Z`

```
backend | 561 passed, 2 warnings in 301.63s (0:05:01)
frontend | ✓ built in 674ms; lint: Found 6 warnings and 0 errors (only-export-components)
docs | gen-code-reference.py --check green
```

## 47925846362 — tag v4.2.5

`a79f133 v4.2.5 push success 2026-12-07T21:42:07Z`

```
backend | 561 passed, 2 warnings in 323.69s (0:05:23)
frontend | ✓ built in 382ms; lint: Found 6 warnings and 0 errors (only-export-components)
docs | gen-code-reference.py --check green
```

## 47941637298 — PR #125 at 1054f54 (release candidate v4.2.6)

`1054f54 pull_request success 2026-12-07T23:10:09Z`

```
backend | 562 passed, 2 warnings in 301.19s (0:05:01)
frontend | ✓ built in 619ms; lint: Found 6 warnings and 0 errors (only-export-components)
docs | gen-code-reference.py --check green
```

## 47942686737 — tag v4.2.6

`65ce2fe v4.2.6 push success 2026-12-07T23:16:14Z`

```
backend | 562 passed, 2 warnings in 346.26s (0:05:46)
frontend | ✓ built in 494ms; lint: Found 6 warnings and 0 errors (only-export-components)
docs | gen-code-reference.py --check green
```

## Appended 2026-12-08 — C08/C09 runs and the final-submission commit

Fetched 2026-12-08 with `gh run view <id> --log`.

## 46300237471 — C08 before baseline 8ee64a2 (PR #100)

`8ee64a2 docs/c08-controlled-change pull_request success 2026-11-29T19:19:27Z`

```
backend | 500 passed, 2 warnings in 217.27s (0:03:37)
frontend | added 431 packages, and audited 432 packages in 7s
frontend | ✓ built in 624ms
frontend | Found 6 warnings and 0 errors.
```

## 46300982046 — C09 PR #102 at d5ae3b7

`d5ae3b7 feat/c09-cancel-cutoff pull_request success 2026-11-29T19:27:18Z`

```
frontend | added 431 packages, and audited 432 packages in 7s
frontend | ✓ built in 660ms
frontend | Found 6 warnings and 0 errors.
backend | 515 passed, 2 warnings in 293.81s (0:04:53)
```

## 48031258796 — main at 79f1759 (after PR #138; an earlier position of the final-submission tag)

`79f1759 main push success 2026-12-08T09:37:09Z`

```
backend | 562 passed, 2 warnings in 321.60s (0:05:21)
frontend | added 431 packages, and audited 432 packages in 6s
frontend | ✓ built in 690ms
frontend | Found 6 warnings and 0 errors.
docs | gen-code-reference.py --check: job success (no output on success)
```

## 48048483109 — PR #139 at b021775 (release 4.2.7 changes)

`b021775 fix/final-review-round pull_request success 2026-12-08T11:18:39Z`

```
backend | 563 passed, 2 warnings in 294.76s (0:04:54)
frontend | ✓ built in 451ms
frontend | Found 6 warnings and 0 errors.
```

## 48049505026 — tag v4.2.7

`0eb7da9 v4.2.7 push success 2026-12-08T11:24:48Z`

```
backend | 563 passed, 2 warnings in 328.51s (0:05:28)
frontend | ✓ built in 541ms
frontend | Found 6 warnings and 0 errors.
```

## 48051596838 — main at f2e4461 (final-submission: v4.2.7 + docs)

`f2e4461 main push success 2026-12-08T11:37:44Z`

```
backend | 563 passed, 2 warnings in 327.65s (0:05:27)
frontend | added 431 packages, and audited 432 packages in 6s
frontend | ✓ built in 528ms
frontend | Found 6 warnings and 0 errors.
```
