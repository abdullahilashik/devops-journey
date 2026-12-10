Every workload so far was designed to **run forever**: web servers, databases, agents. If they stop, Kubernetes restarts them.

But many real tasks are meant to **run once and finish**:
* A **database migration** before a new release.
* A nightly **backup** or **report** generation.
* A **cleanup** that deletes expired sessions every hour.

If you ran these in a Deployment, Kubernetes would see the container exit and restart it... forever.

This is **Step 18: Jobs & CronJobs — Batch and Scheduled Work**.

---

### Job vs. CronJob

| Object | Meaning | Analogy |
| :--- | :--- | :--- |
| **Job** | Run a task **until it succeeds**, then stop. Retry on failure. | Running a script once by hand. |
| **CronJob** | Create a Job **on a schedule** (every hour, every night). | A Linux `crontab` entry. |

---

### Step 18.1: Create Your First Job

In `k8s-learning`, create `job.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: report-job
spec:
  completions: 3
  parallelism: 1
  backoffLimit: 2
  ttlSecondsAfterFinished: 300
  template:
    spec:
      restartPolicy: Never
      containers:
      - name: worker
        image: busybox:1.36
        command: ["sh", "-c", "echo Generating report on $(hostname); sleep 5; echo Done"]
```

---

### Step 18.2: Dissecting `job.yaml`

* **`apiVersion: batch/v1`**: Jobs and CronJobs live in the `batch` API group.
* **`completions: 3`**: The task must succeed **3 times** in total (e.g., 3 report chunks).
* **`parallelism: 1`**: Run at most **1 Pod at a time**. Set `3` to run all three simultaneously.
* **`backoffLimit: 2`**: If a Pod fails, retry up to 2 more times, then mark the Job **Failed**. Retries wait longer each time (10s, 20s, 40s...): this growing wait is called **exponential back-off**.
* **`ttlSecondsAfterFinished: 300`**: Automatically delete the finished Job (and its Pods) 5 minutes after it completes. Without this, finished Jobs pile up forever.
* **`restartPolicy: Never`**: **Required** for Jobs: it must be `Never` or `OnFailure` (the default `Always` is not allowed).
  * `Never`: a failed container is not restarted; the Job creates a **new Pod** for the retry.
  * `OnFailure`: the same Pod restarts its container in place.

---

### Step 18.3: Run It and Watch

```bash
kubectl apply -f job.yaml
kubectl get pods -l job-name=report-job -w
```

*(Kubernetes automatically labels Job Pods with `job-name=<name>`.)*

You will see Pods run **one after another**, each going `Running` → `Completed`.

Then check the Job:

```bash
kubectl get jobs
```

```text
NAME         STATUS     COMPLETIONS   DURATION   AGE
report-job   Complete   3/3           24s        30s
```

Read the output of the Job (`kubectl logs job/<name>` picks one of its Pods):

```bash
kubectl logs job/report-job
```

```text
Generating report on report-job-x7k2p
Done
```

Notice: the Pods show `STATUS: Completed`, not `Running`. A completed Pod is **not** an error: it means the task finished with exit code `0`.

---

### Step 18.4: The Failure Experiment

Create `failing-job.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: failing-job
spec:
  backoffLimit: 2
  template:
    spec:
      restartPolicy: Never
      containers:
      - name: worker
        image: busybox:1.36
        command: ["sh", "-c", "echo Connecting to backup server...; exit 1"]
```

* **`exit 1`**: Any non-zero exit code means failure.

```bash
kubectl apply -f failing-job.yaml
kubectl get pods -l job-name=failing-job -w
```

After about a minute you will see **3 failed Pods** (1 original + 2 retries), each with `STATUS: Error`, and the gaps between them growing.

Now ask why the Job stopped:

```bash
kubectl describe job failing-job
```

At the bottom, in **Events**:

```text
Warning  BackoffLimitExceeded  job-controller  Job has reached the specified backoff limit
```

The failed Pods are kept (not auto-deleted) **on purpose**, so you can read their logs:

```bash
kubectl logs job/failing-job
```

Clean up both Jobs:

```bash
kubectl delete job report-job failing-job
```

---

### Step 18.5: Scheduling with a CronJob

Create `cronjob.yaml`:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: db-cleanup
spec:
  schedule: "*/1 * * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 1
  jobTemplate:
    spec:
      backoffLimit: 1
      template:
        spec:
          restartPolicy: OnFailure
          containers:
          - name: cleanup
            image: busybox:1.36
            command: ["sh", "-c", "date; echo Deleting expired sessions..."]
```

---

### Step 18.6: Dissecting the CronJob

#### `schedule: "*/1 * * * *"` — Cron Syntax

Five fields, separated by spaces:

```text
 ┌───────── minute        (0 - 59)
 │ ┌─────── hour          (0 - 23)
 │ │ ┌───── day of month  (1 - 31)
 │ │ │ ┌─── month         (1 - 12)
 │ │ │ │ ┌─ day of week   (0 - 6, Sunday = 0)
 │ │ │ │ │
 * * * * *
```

| Schedule | Meaning |
| :--- | :--- |
| `*/1 * * * *` | Every minute (good for testing) |
| `0 * * * *` | Every hour, at minute 0 |
| `0 2 * * *` | Every day at 02:00 |
| `0 2 * * 0` | Every Sunday at 02:00 |

* **`timeZone`**: Which clock the schedule follows. Without it, the cluster's controller time zone is used (usually UTC). Use a name like `Asia/Tokyo` or `Europe/London` for local business hours.
* **`concurrencyPolicy: Forbid`**: If the previous run is **still running** when the next one is due, **skip** the new one. Prevents two cleanups (or two backups) fighting over the same data. Other options: `Allow` (default, run both) and `Replace` (kill the old one, start the new one).
* **`successfulJobsHistoryLimit: 3` / `failedJobsHistoryLimit: 1`**: How many finished Jobs to keep for inspection.
* **`jobTemplate:`**: A full Job spec. Every minute, the CronJob stamps out a new Job from it, just like a Deployment stamps out Pods from its template.

---

### Step 18.7: Watch the Schedule Fire

```bash
kubectl apply -f cronjob.yaml
kubectl get cronjob
```

```text
NAME         SCHEDULE      TIMEZONE   SUSPEND   ACTIVE   LAST SCHEDULE   AGE
db-cleanup   */1 * * * *   Etc/UTC    False     0        <none>          10s
```

Watch Jobs being created every minute:

```bash
kubectl get jobs -w
```

After 4–5 minutes, run `kubectl get jobs` again. You'll see **only 3** completed Jobs listed: the history limit deletes older ones automatically.

Read the latest run's output (copy a Job name from the list):

```bash
kubectl logs job/<JOB-NAME>
```

---

### Step 18.8: Run a CronJob Manually (The On-Call Trick)

At 3 a.m. an engineer asks: *"Can you run the cleanup now instead of waiting for the schedule?"*

```bash
kubectl create job cleanup-manual --from=cronjob/db-cleanup
```

This creates a one-off Job from the CronJob's template immediately. Very common in real operations.

---

### Step 18.9: Pause the Schedule

Add `suspend: true` under `spec:` in `cronjob.yaml`:

```yaml
spec:
  schedule: "*/1 * * * *"
  suspend: true
```

```bash
kubectl apply -f cronjob.yaml
kubectl get cronjob
```

`SUSPEND` now shows `True`, and no new Jobs are created. Set it back to `false` to resume. Teams use this during maintenance windows.

Clean up:

```bash
kubectl delete -f cronjob.yaml
kubectl delete job cleanup-manual
```

Deleting a CronJob also deletes the Jobs it created.

---

### The Senior Engineer Insight: Make Jobs Idempotent

Kubernetes guarantees a Job runs **at least once**, not **exactly once**. A node crash mid-run causes a retry; a CronJob can occasionally fire twice.

So write batch tasks to be **idempotent**: running them twice gives the same result as running them once. For example: `DELETE FROM sessions WHERE expires_at < now()` is safe to repeat; `UPDATE accounts SET balance = balance - 10` is not.

---

### Your Turn
1. Run `job.yaml` and watch 3 Pods complete one after another.
2. Run `failing-job.yaml` and find `BackoffLimitExceeded` in `describe`.
3. Create the CronJob, watch it fire every minute, and confirm the history limit.
4. Trigger it manually with `kubectl create job --from=cronjob/...`.
5. Suspend it, then clean up.

Once you've watched the schedule fire, we will move to **Step 19: Init Containers & Sidecars — Multi-Container Pod Patterns**.
