Welcome. My goal is not just to teach you PM2 commands, but to show you *why* production apps need a process manager at all. We go step by step, and every new term gets explained.

First, let's see the problem with our own eyes, then fix it.

This is **Step 1: Installing PM2 and Running Your First App**.

---

### The Problem: `node app.js` Is Fragile

When you run `node app.js`:
* The app is tied to your terminal. Close the terminal, and the app stops.
* If the app throws an unhandled error, the process exits and **stays dead**.
* Nobody restarts it after a server reboot.

PM2 runs your app in the **background**, under a small supervisor program called the **PM2 daemon** (a *daemon* is a program that runs in the background with no window, waiting to do work). The daemon starts your app and keeps watching it.

---

### Step 1.1: Create the Lab App

Create a working folder and a small Express app. We'll use the same app for the whole tutorial.

```bash
mkdir pm2-lab
cd pm2-lab
npm init -y
npm install express
```

Create `app.js`:

```javascript
const express = require('express');
const app = express();
const port = process.env.PORT || 3000;

// Normal page: shows which process answered
app.get('/', (req, res) => {
  res.send(`Hello from PM2! Process ID: ${process.pid}\n`);
});

// Crashes the whole process on purpose (used in Step 3)
app.get('/crash', (req, res) => {
  res.send('Crashing in 100 ms...\n');
  setTimeout(() => { throw new Error('Deliberate crash'); }, 100);
});

// Leaks memory on purpose (used in Step 3)
const leak = [];
app.get('/leak', (req, res) => {
  leak.push(Buffer.alloc(50 * 1024 * 1024, 1)); // hold on to 50 MB more
  res.send(`Leaked ${leak.length * 50} MB so far\n`);
});

app.listen(port, () => {
  console.log(`Listening on http://localhost:${port} (pid ${process.pid})`);
});
```

`process.pid` is the **process ID**: the number the operating system gives each running program. It lets us see *which* process answered a request, which matters in Step 5.

---

### Step 1.2: Install PM2

PM2 is installed **globally** (`-g`), so the `pm2` command works in any folder:

```bash
npm install -g pm2
pm2 --version
```

If you see a version number, PM2 is ready.

---

### Step 1.3: Start the App with PM2

```bash
pm2 start app.js --name web
```

* `start app.js`: the script to run.
* `--name web`: a friendly name. Without it, PM2 uses the file name (`app`).

PM2 prints a table:

```text
┌────┬────────┬──────┬───┬────────┬──────┬──────────┐
│ id │ name   │ mode │ ↺ │ status │ cpu  │ memory   │
├────┼────────┼──────┼───┼────────┼──────┼──────────┤
│ 0  │ web    │ fork │ 0 │ online │ 0%   │ 45.2mb   │
└────┴────────┴──────┴───┴────────┴──────┴──────────┘
```

* **id**: PM2's own number for the process. You can use it instead of the name.
* **mode**: `fork` means a single copy of the app. (Step 5 introduces `cluster`.)
* **↺**: how many times PM2 has restarted it.
* **status**: `online` means running.

Open http://localhost:3000 in your browser.

---

### Step 1.4: Prove It Survives Your Terminal

Close the terminal window completely. Open a new one and refresh http://localhost:3000.

The app still answers, because it belongs to the PM2 daemon, not to your terminal.

---

### Your Turn
1. Create `pm2-lab/app.js` and start it with `pm2 start app.js --name web`.
2. Close your terminal, open a new one, and confirm the page still loads.
3. Note the **Process ID** shown on the page. Once that works, we move to **Step 2: Managing Processes Day to Day**.
