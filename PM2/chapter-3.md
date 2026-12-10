Real apps crash. A database drops a connection, a library throws an error nobody caught, a memory leak slowly eats the server. You can't prevent every bug, but you **can** make sure one bug doesn't mean a dead website at 3 a.m.

This is **Step 3: Self-Healing — Auto-Restarts and Memory Limits**.

---

### Step 3.1: Crash the App and Watch PM2 Revive It

In one terminal, watch the logs:

```bash
pm2 logs web
```

In your browser, open http://localhost:3000/crash.

In the logs you'll see the error `Deliberate crash`, followed almost immediately by a fresh `Listening on ...` line with a **new process ID**. Run:

```bash
pm2 list
```

The **↺** column went from `0` to `1`. PM2 noticed the process exited and started a new one. This behaviour is called **autorestart**, and it is on by default.

---

### Step 3.2: Restart Before a Memory Leak Hurts

A **memory leak** is when an app keeps memory it no longer needs, so its memory use grows until the server runs out. PM2 can restart the app when it crosses a limit:

```bash
pm2 delete web
pm2 start app.js --name web --max-memory-restart 200M
```

Now open http://localhost:3000/leak several times. Each visit holds 50 MB more. Watch with:

```bash
pm2 monit
```

When memory passes 200 MB, PM2 restarts the app and memory drops back to normal. A restart is not a fix (you still need to find the leak), but it keeps the server alive while you do.

> PM2 checks memory every few seconds, not instantly, so the number can briefly go a little above the limit.

---

### Step 3.3: Stop a Crash Loop

What if the app crashes **on startup**, for example because a required setting is missing? PM2 would restart it forever, filling logs and wasting CPU. This is a **crash loop**. Three settings control it:

| Option | Meaning |
| :--- | :--- |
| `--max-restarts 10` | Give up after 10 **unstable** restarts in a row. The status becomes `errored`. |
| `--min-uptime 5000` | A run shorter than 5000 ms (5 seconds) counts as **unstable**. |
| `--exp-backoff-restart-delay 100` | Wait longer after each failed restart: about 100 ms, then 150, 225 and so on, up to 15 seconds. The delay resets once the app stays up for 30 seconds. |

Example:

```bash
pm2 delete web
pm2 start app.js --name web --max-restarts 10 --min-uptime 5000 --exp-backoff-restart-delay 100
```

**Exponential backoff** (each wait grows by a fixed factor) is the standard production answer to a crash loop: if a database is down for a minute, the app keeps retrying, but gently.

---

### Your Turn
1. Crash the app with `/crash` and confirm the **↺** counter increases.
2. Start it with `--max-memory-restart 200M`, hit `/leak` until it restarts, and watch it happen in `pm2 monit`.
3. Notice how long these command lines are getting. That's exactly the problem we solve in **Step 4: The Ecosystem File — Configuration as Code**.
