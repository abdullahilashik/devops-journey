Running `node index.js` in a terminal is fine on your laptop. In production it fails in every way that matters: close the terminal and the app dies, an unhandled error kills it for good, a server reboot leaves it off, and it uses only one CPU core no matter how many the machine has.

**PM2** is a **process manager** for Node.js: a program that starts your app, watches it, restarts it when it crashes, spreads it across CPU cores, collects its logs, and brings it back after a reboot. It is one of the most common ways to run Node.js on a plain Linux server (a VM, or virtual machine) without Kubernetes.

Here is the roadmap for this tutorial. Each phase builds on the one before it.

---

### Phase 1: Run and Manage Processes
* Install PM2 and start a real Express app as a **background process** (a program that keeps running after you close the terminal).
* Learn the daily commands: `pm2 list`, `pm2 logs`, `pm2 restart`, `pm2 stop`, `pm2 delete`, `pm2 show`, `pm2 monit`.

---

### Phase 2: Make the App Self-Healing
* Watch PM2 restart a crashed app automatically.
* Restart an app that leaks memory before it takes down the server (`max_memory_restart`).
* Stop a broken app from restarting forever (`max_restarts`, `min_uptime`, backoff delays).

---

### Phase 3: Configuration as Code
* Replace long command lines with an **ecosystem file** (`ecosystem.config.js`): one file that describes every app, its settings and its environment variables.
* Switch between `development` and `production` settings with one flag.

---

### Phase 4: Performance and Zero Downtime
* Use **cluster mode** to run one copy of the app per CPU core behind a single port.
* Ship new code with `pm2 reload`, which replaces copies one at a time so users never see an error.
* Write **graceful shutdown** code, so in-flight requests finish before a process exits.

---

### Phase 5: Production Operations
* Find log files, add timestamps, and stop logs from filling the disk with **log rotation**.
* Make PM2 start again on boot with `pm2 startup` and `pm2 save`.
* Run PM2 inside Docker with `pm2-runtime`.

---

### Phase 6: Capstone
* Put everything together: a clustered, self-healing, log-rotated app that survives reboots, described in one ecosystem file.

---

### Your Lab Setup
* **Node.js 18 or newer** and **npm** on your machine.
* A terminal. On Windows, most commands work in PowerShell; the boot-startup chapter (Step 7) uses an Ubuntu VM made with Multipass, because `pm2 startup` supports Linux and macOS, not Windows.
* A working folder called `pm2-lab`, which we create in Step 1.
