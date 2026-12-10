Your app runs in the background. Now you need to operate it: check its health, read its output, and restart or stop it when needed. These commands are what you'll type most often on a real server.

This is **Step 2: Managing Processes Day to Day**.

---

### Step 2.1: List Everything PM2 Manages

```bash
pm2 list
```

`pm2 ls` and `pm2 status` do the same thing. Make this your first command whenever you log in to a server: it tells you instantly what's running, what's stopped, and what keeps restarting (a high **↺** number is a warning sign).

---

### Step 2.2: Read the Logs

PM2 captures everything your app writes with `console.log` (called **stdout**, "standard output") and `console.error` (called **stderr**, "standard error").

```bash
pm2 logs web
```

This **streams** logs live, like `tail -f`. Press `Ctrl+C` to stop watching (the app keeps running).

Useful variations:

```bash
pm2 logs web --lines 100   # show the last 100 lines first
pm2 logs web --err         # only errors
pm2 logs                   # all apps at once
```

---

### Step 2.3: Restart, Stop, Start, Delete

| Command | What it does |
| :--- | :--- |
| `pm2 restart web` | Kills the process and starts it again. There is a short moment with no process, so requests can fail. |
| `pm2 stop web` | Stops the process but **keeps it in the list** (status `stopped`). |
| `pm2 start web` | Starts a stopped process again, using its saved settings. |
| `pm2 delete web` | Stops it **and removes it** from PM2's list. |

Try them in order and run `pm2 list` after each one to see the status change. Finish with `pm2 start web` (or `pm2 start app.js --name web` if you deleted it).

Every command also accepts `all` (for example, `pm2 restart all`) or the numeric **id**.

---

### Step 2.4: Inspect One Process in Detail

```bash
pm2 show web
```

This prints everything PM2 knows about the process, including:
* **script path** and **exec cwd** (the folder it runs in),
* **restarts** and **uptime**,
* **out log path** and **error log path**: the exact files the logs are written to.

When something behaves strangely, `pm2 show` is your equivalent of `kubectl describe`.

---

### Step 2.5: Live Dashboard

```bash
pm2 monit
```

A terminal dashboard opens with live CPU and memory per process, plus logs. Press `q` to quit.

---

### Your Turn
1. Run `pm2 logs web`, refresh http://localhost:3000 a few times, and watch for output.
2. Run `pm2 show web` and find the **out log path**.
3. Stop, start and restart the app, checking `pm2 list` each time. Then we move to **Step 3: Self-Healing — Auto-Restarts and Memory Limits**.
