\newpage

# 3. Secret-workload results

> **PENDING: secret.csv not released.** This table is empty on purpose; it contains no results.

| algo | AVG_WT | AVG_TAT | AVG_RT | SWITCHES |
|---------|-------|-------|-------|-------|
| FCFS | | | | |
| SJF | | | | |
| SRTF | | | | |
| Priority | | | | |
| RR q=4 | | | | |

`advise` RECOMMEND: (pending)

Commands that will fill it, after the file is saved as `workloads/secret.csv`:

```
python3 -m minios
load workloads/secret.csv
sched fcfs
sched sjf
sched srtf
sched priority
sched rr 4
advise workloads/secret.csv
```

# 4. Change-request note

> **PENDING: CR A / CR B not released.** No change request has been implemented.

| Request | What was asked | What changed | Lines touched |
|----|---------|---------|-------|
| CR A | (pending) | (pending) | (pending) |
| CR B | (pending) | (pending) | (pending) |
