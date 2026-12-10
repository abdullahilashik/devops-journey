`pm2 logs` is great for watching live. But during an incident you'll ask questions like *"what happened at 02:14?"*, and you'll need log lines with **timestamps**. And log files that grow forever will, one day, fill the disk and take the server down with them.

This is **Step 6: Logs in Production**.

---

### Step 6.1: Where Logs Live

By default, PM2 writes two files per app in its home folder (`~/.pm2/logs/`, where `~` means your user's home folder):

* `web-out.log`: everything from `console.log` (stdout).
* `web-error.log`: everything from `console.error` (stderr).

In cluster mode, each worker gets its own pair, with the worker's id added (for example `web-out-0.log`). Confirm the exact paths with:

```bash
pm2 show web
```

---

### Step 6.2: Better Log Settings in the Ecosystem File

Add these to the `web` app:

```javascript
      out_file: './logs/web-out.log',
      error_file: './logs/web-error.log',
      merge_logs: true,                      // one file for all cluster workers
      log_date_format: 'YYYY-MM-DD HH:mm:ss Z',
```

* `out_file` / `error_file`: keep the logs next to the project, where you'll look for them.
* `merge_logs`: all workers write to the same two files instead of one pair each.
* `log_date_format`: puts a timestamp at the start of every line. `Z` adds the time-zone offset, which saves a lot of confusion when servers and people are in different time zones.

Apply and check:

```bash
pm2 delete web
pm2 start ecosystem.config.js
pm2 logs web --lines 5
```

Every line now starts with a date and time.

---

### Step 6.3: Log Rotation

**Log rotation** means: when a log file gets too big (or a day passes), rename it, start a fresh file, and delete the oldest copies. PM2 does this with a **module** (a plugin installed into PM2):

```bash
pm2 install pm2-logrotate
```

Then set your limits:

```bash
pm2 set pm2-logrotate:max_size 10M     # rotate when a file reaches 10 MB
pm2 set pm2-logrotate:retain 7         # keep the 7 most recent rotated files
pm2 set pm2-logrotate:compress true    # gzip old files to save space
```

The module runs as its own process. You'll see `pm2-logrotate` in `pm2 list` under a separate **Module** section.

---

### Step 6.4: Clearing Logs

```bash
pm2 flush web   # empty this app's log files
```

Only do this when you are sure you don't need the history.

---

### Your Turn
1. Add the log settings and confirm each line has a timestamp.
2. Install `pm2-logrotate` and set `max_size` and `retain`.
3. Run `pm2 conf pm2-logrotate` to see the module's current settings. Then we move to **Step 7: Surviving Server Reboots**.
