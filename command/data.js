window.COMMAND = {
 "built": "2026-12-17T22:06:41",
 "wings": [
  {
   "id": "bridge",
   "name": "The Bridge",
   "color": "#e5383b"
  },
  {
   "id": "strategy",
   "name": "Strategy Bay",
   "color": "#7fb4ff"
  },
  {
   "id": "backtest",
   "name": "Backtest Pit",
   "color": "#b48cff"
  },
  {
   "id": "research",
   "name": "Research Archives",
   "color": "#57c9c0"
  },
  {
   "id": "market",
   "name": "Market Watch",
   "color": "#f2a93b"
  },
  {
   "id": "risk",
   "name": "Risk Chamber",
   "color": "#ff6b6b"
  },
  {
   "id": "journal",
   "name": "Journal Vault",
   "color": "#a9b3c1"
  }
 ],
 "agents": [
  {
   "id": "marshal",
   "name": "Marshal Drace",
   "role": "Supreme Commander",
   "wing": "bridge",
   "kind": "commander",
   "reports_to": "boss",
   "gap_hours": 24,
   "duty": "Reads every wing's report, escalates failures and puts final decisions in front of the Boss.",
   "chain": [
    "boss"
   ],
   "status": "on shift",
   "last": "Nothing is cleared for production. The pair method goes to a paper trial only.",
   "last_ts": "2026-12-17T21:35:00",
   "needs": ""
  },
  {
   "id": "orion",
   "name": "Orion Watch Protocol",
   "role": "Watch officer",
   "wing": "bridge",
   "kind": "drone",
   "reports_to": "marshal",
   "gap_hours": 24,
   "duty": "Flags any agent that has gone silent past its allowed gap or drifted off its brief.",
   "chain": [
    "marshal",
    "boss"
   ],
   "status": "on shift",
   "last": "All fifteen agents accounted for.",
   "last_ts": "2026-12-17T21:32:00",
   "needs": ""
  },
  {
   "id": "bolt",
   "name": "Bolt",
   "role": "Weekly improvement officer",
   "wing": "bridge",
   "kind": "droid",
   "reports_to": "marshal",
   "gap_hours": 168,
   "duty": "Once a week reads every mistake across the wings and proposes exactly one fix per problem.",
   "chain": [
    "marshal",
    "boss"
   ],
   "status": "idle",
   "last": "Review of the desk's notes: nine problems found, one fix each, all applied.",
   "last_ts": "2026-12-17T21:30:00",
   "needs": ""
  },
  {
   "id": "vector",
   "name": "Vector",
   "role": "Approach designer",
   "wing": "strategy",
   "kind": "officer",
   "reports_to": "marshal",
   "gap_hours": 72,
   "duty": "Designs new ways of quoting and writes each as an idea with what would prove it wrong.",
   "chain": [
    "marshal",
    "boss"
   ],
   "status": "idle",
   "last": "No new approach proposed. Waiting on the queue answer before designing around the pair method.",
   "last_ts": "2026-12-17T21:20:00",
   "needs": ""
  },
  {
   "id": "codex",
   "name": "Codex",
   "role": "Playbook keeper",
   "wing": "strategy",
   "kind": "officer",
   "reports_to": "marshal",
   "gap_hours": 72,
   "duty": "Keeps the strategy and model notes accurate against the code.",
   "chain": [
    "marshal",
    "boss"
   ],
   "status": "idle",
   "last": "Wrote nine model notes and checked every formula against the replay code.",
   "last_ts": "2026-12-17T20:40:00",
   "needs": ""
  },
  {
   "id": "anvil",
   "name": "Anvil",
   "role": "Replay engineer",
   "wing": "backtest",
   "kind": "tech",
   "reports_to": "marshal",
   "gap_hours": 72,
   "duty": "Runs the replays on saved Kalshi quotes and trades and files the run.",
   "chain": [
    "marshal",
    "boss"
   ],
   "status": "on shift",
   "last": "Replayed 487 Kalshi game markets across 25 approaches with real start times.",
   "last_ts": "2026-12-17T20:56:00",
   "needs": ""
  },
  {
   "id": "gauge",
   "name": "Gauge",
   "role": "Fill and queue auditor",
   "wing": "backtest",
   "kind": "tech",
   "reports_to": "marshal",
   "gap_hours": 72,
   "duty": "Checks every result against strict fills and the recorded order books.",
   "chain": [
    "marshal",
    "boss"
   ],
   "status": "blocked",
   "last": "Pair result holds on one evening of recorded books for three sports.",
   "last_ts": "2026-12-17T21:10:00",
   "needs": "Order-book recordings on NFL and college football game days."
  },
  {
   "id": "cipher",
   "name": "Cipher",
   "role": "Edge analyst",
   "wing": "research",
   "kind": "intel",
   "reports_to": "marshal",
   "gap_hours": 72,
   "duty": "Mines past data for patterns and writes each as one question with what would settle it.",
   "chain": [
    "marshal",
    "boss"
   ],
   "status": "on shift",
   "last": "Opened two questions: queue depth on football game days, and whether the value maker holds on more games.",
   "last_ts": "2026-12-17T21:14:00",
   "needs": ""
  },
  {
   "id": "relic",
   "name": "Relic",
   "role": "Archivist",
   "wing": "research",
   "kind": "officer",
   "reports_to": "marshal",
   "gap_hours": 168,
   "duty": "Keeps what earlier versions and the reference bot taught, and what was discarded and why.",
   "chain": [
    "marshal",
    "boss"
   ],
   "status": "idle",
   "last": "Corrected three stale figures in the older research notes against the saved results.",
   "last_ts": "2026-12-17T21:16:00",
   "needs": ""
  },
  {
   "id": "sentry",
   "name": "Sentry",
   "role": "Market scanner",
   "wing": "market",
   "kind": "fleet",
   "reports_to": "marshal",
   "gap_hours": 24,
   "duty": "Scans open Kalshi game markets and records their order books. Places no orders.",
   "chain": [
    "marshal",
    "boss"
   ],
   "status": "idle",
   "last": "Recorded the order books of 69 open game markets: 10 snapshots over 90 minutes.",
   "last_ts": "2026-12-17T19:04:00",
   "needs": ""
  },
  {
   "id": "spotter",
   "name": "Spotter",
   "role": "Opportunity spotter",
   "wing": "market",
   "kind": "fleet",
   "reports_to": "marshal",
   "gap_hours": 24,
   "duty": "Flags the moments a game's two asks add to 102 or more.",
   "chain": [
    "marshal",
    "boss"
   ],
   "status": "idle",
   "last": "Found 102-or-more moments in NBA, NHL and college basketball. None seen in NFL or college football.",
   "last_ts": "2026-12-17T19:20:00",
   "needs": ""
  },
  {
   "id": "warden",
   "name": "Warden",
   "role": "Inventory and drawdown",
   "wing": "risk",
   "kind": "intel",
   "reports_to": "marshal",
   "gap_hours": 72,
   "duty": "Lists every approach whose worst run-down is larger than what it made.",
   "chain": [
    "marshal",
    "boss"
   ],
   "status": "on shift",
   "last": "Flagged 8 approaches whose worst run-down is larger than what they made.",
   "last_ts": "2026-12-17T21:02:00",
   "needs": ""
  },
  {
   "id": "toll",
   "name": "Toll",
   "role": "Fee auditor",
   "wing": "risk",
   "kind": "intel",
   "reports_to": "marshal",
   "gap_hours": 72,
   "duty": "Tracks what fees take from each approach.",
   "chain": [
    "marshal",
    "boss"
   ],
   "status": "on shift",
   "last": "Joining the best bid and ask paid 48.67 units in fees on about 138,000 contracts.",
   "last_ts": "2026-12-17T21:05:00",
   "needs": ""
  },
  {
   "id": "ledger",
   "name": "Ledger",
   "role": "Daily log keeper",
   "wing": "journal",
   "kind": "officer",
   "reports_to": "marshal",
   "gap_hours": 48,
   "duty": "Writes the daily report: what was seen, what was done and why.",
   "chain": [
    "marshal",
    "boss"
   ],
   "status": "idle",
   "last": "No daily report filed yet. The journal has no entries.",
   "last_ts": "2026-12-17T21:25:00",
   "needs": ""
  },
  {
   "id": "echo",
   "name": "Echo",
   "role": "Lessons officer",
   "wing": "journal",
   "kind": "officer",
   "reports_to": "marshal",
   "gap_hours": 168,
   "duty": "Pulls the one lesson out of each day's log.",
   "chain": [
    "marshal",
    "boss"
   ],
   "status": "idle",
   "last": "No report filed yet.",
   "last_ts": "",
   "needs": ""
  }
 ],
 "log": [
  {
   "ts": "2026-12-17T21:35:00",
   "agent": "marshal",
   "status": "on shift",
   "text": "Nothing is cleared for production. The pair method goes to a paper trial only."
  },
  {
   "ts": "2026-12-17T21:32:00",
   "agent": "orion",
   "status": "on shift",
   "text": "All fifteen agents accounted for."
  },
  {
   "ts": "2026-12-17T21:30:00",
   "agent": "bolt",
   "status": "idle",
   "text": "Review of the desk's notes: nine problems found, one fix each, all applied."
  },
  {
   "ts": "2026-12-17T21:25:00",
   "agent": "ledger",
   "status": "idle",
   "text": "No daily report filed yet. The journal has no entries."
  },
  {
   "ts": "2026-12-17T21:20:00",
   "agent": "vector",
   "status": "idle",
   "text": "No new approach proposed. Waiting on the queue answer before designing around the pair method."
  },
  {
   "ts": "2026-12-17T21:16:00",
   "agent": "relic",
   "status": "idle",
   "text": "Corrected three stale figures in the older research notes against the saved results."
  },
  {
   "ts": "2026-12-17T21:14:00",
   "agent": "cipher",
   "status": "on shift",
   "text": "Opened two questions: queue depth on football game days, and whether the value maker holds on more games."
  },
  {
   "ts": "2026-12-17T21:10:00",
   "agent": "gauge",
   "status": "blocked",
   "text": "Pair result holds on one evening of recorded books for three sports.",
   "needs": "Order-book recordings on NFL and college football game days."
  },
  {
   "ts": "2026-12-17T21:05:00",
   "agent": "toll",
   "status": "on shift",
   "text": "Joining the best bid and ask paid 48.67 units in fees on about 138,000 contracts."
  },
  {
   "ts": "2026-12-17T21:02:00",
   "agent": "warden",
   "status": "on shift",
   "text": "Flagged 8 approaches whose worst run-down is larger than what they made."
  },
  {
   "ts": "2026-12-17T20:56:00",
   "agent": "anvil",
   "status": "on shift",
   "text": "Replayed 487 Kalshi game markets across 25 approaches with real start times."
  },
  {
   "ts": "2026-12-17T20:40:00",
   "agent": "codex",
   "status": "idle",
   "text": "Wrote nine model notes and checked every formula against the replay code."
  },
  {
   "ts": "2026-12-17T19:20:00",
   "agent": "spotter",
   "status": "idle",
   "text": "Found 102-or-more moments in NBA, NHL and college basketball. None seen in NFL or college football."
  },
  {
   "ts": "2026-12-17T19:04:00",
   "agent": "sentry",
   "status": "idle",
   "text": "Recorded the order books of 69 open game markets: 10 snapshots over 90 minutes."
  }
 ],
 "board": [
  {
   "name": "One-sided value maker",
   "net": 19.86,
   "strict": 6.02,
   "drawdown": 9.63,
   "games": 170,
   "clearance": "not cleared"
  },
  {
   "name": "Sell both sides, keep the excess",
   "net": 5.18,
   "strict": 0.55,
   "drawdown": 5.81,
   "games": 230,
   "clearance": "not cleared"
  },
  {
   "name": "Sell both sides (pair)",
   "net": 3.97,
   "strict": -0.56,
   "drawdown": 0.33,
   "games": 230,
   "clearance": "paper trial"
  },
  {
   "name": "Sell both sides, as first written",
   "net": 2.76,
   "strict": -6.05,
   "drawdown": 0.26,
   "games": 230,
   "clearance": "not cleared"
  },
  {
   "name": "Wide markets only",
   "net": 0.0,
   "strict": 0.0,
   "drawdown": 0.0,
   "games": 3,
   "clearance": "not cleared"
  },
  {
   "name": "Ensemble",
   "net": 0.0,
   "strict": 0.0,
   "drawdown": 0.0,
   "games": 3,
   "clearance": "not cleared"
  },
  {
   "name": "Hold to the result",
   "net": -0.02,
   "strict": 0.59,
   "drawdown": 1.87,
   "games": 244,
   "clearance": "not cleared"
  },
  {
   "name": "Stop adding 30 minutes before the start",
   "net": -0.31,
   "strict": -0.25,
   "drawdown": 0.31,
   "games": 244,
   "clearance": "not cleared"
  },
  {
   "name": "Size shrinks with volatility",
   "net": -0.31,
   "strict": -0.23,
   "drawdown": 0.31,
   "games": 244,
   "clearance": "not cleared"
  },
  {
   "name": "Fast-market guard",
   "net": -0.33,
   "strict": -0.25,
   "drawdown": 0.33,
   "games": 244,
   "clearance": "not cleared"
  },
  {
   "name": "Size shrinks with position",
   "net": -0.34,
   "strict": -0.23,
   "drawdown": 0.34,
   "games": 244,
   "clearance": "not cleared"
  },
  {
   "name": "Simplified, tuned",
   "net": -0.35,
   "strict": -0.25,
   "drawdown": 0.35,
   "games": 244,
   "clearance": "not cleared"
  },
  {
   "name": "Lean with order flow",
   "net": -0.43,
   "strict": -0.29,
   "drawdown": 0.43,
   "games": 244,
   "clearance": "not cleared"
  },
  {
   "name": "Reference bot, its market selection",
   "net": -0.5,
   "strict": -0.2,
   "drawdown": 0.5,
   "games": 99,
   "clearance": "not cleared"
  },
  {
   "name": "Quote around the sharp fair price",
   "net": -0.56,
   "strict": -0.39,
   "drawdown": 0.56,
   "games": 170,
   "clearance": "not cleared"
  },
  {
   "name": "Binary-adapted, corrected",
   "net": -0.77,
   "strict": -0.55,
   "drawdown": 0.77,
   "games": 244,
   "clearance": "not cleared"
  },
  {
   "name": "Binary-adapted as pasted",
   "net": -1.08,
   "strict": -0.77,
   "drawdown": 1.08,
   "games": 244,
   "clearance": "not cleared"
  },
  {
   "name": "Simplified as pasted",
   "net": -1.1,
   "strict": -0.74,
   "drawdown": 1.1,
   "games": 244,
   "clearance": "not cleared"
  },
  {
   "name": "Reference bot as shipped",
   "net": -1.17,
   "strict": -0.65,
   "drawdown": 1.17,
   "games": 244,
   "clearance": "not cleared"
  },
  {
   "name": "Spread widens with volatility",
   "net": -3.09,
   "strict": -3.1,
   "drawdown": 3.09,
   "games": 244,
   "clearance": "not cleared"
  },
  {
   "name": "Reference bot, quoting through the game",
   "net": -6.5,
   "strict": -13.06,
   "drawdown": 8.04,
   "games": 60,
   "clearance": "not cleared"
  },
  {
   "name": "Join the best bid and ask",
   "net": -9.65,
   "strict": -8.69,
   "drawdown": 9.65,
   "games": 244,
   "clearance": "not cleared"
  },
  {
   "name": "Classic Avellaneda-Stoikov, corrected",
   "net": -11.4,
   "strict": -3.62,
   "drawdown": 11.4,
   "games": 244,
   "clearance": "not cleared"
  },
  {
   "name": "Classic Avellaneda-Stoikov as pasted",
   "net": -15.84,
   "strict": -7.91,
   "drawdown": 15.84,
   "games": 244,
   "clearance": "not cleared"
  },
  {
   "name": "Quote through the game",
   "net": -20.35,
   "strict": -21.95,
   "drawdown": 20.68,
   "games": 60,
   "clearance": "not cleared"
  }
 ],
 "addons": [
  {
   "id": "build",
   "name": "Build and test",
   "items": [
    {
     "name": "Superpowers",
     "what": "Planning, test-first and review workflow skills",
     "status": "ready"
    },
    {
     "name": "gstack",
     "what": "Development workflow skill pack",
     "status": "ready"
    },
    {
     "name": "graphify",
     "what": "Draws a map of how the code connects",
     "status": "ready"
    },
    {
     "name": "GitHub CLI",
     "what": "Repos, pull requests and releases from the terminal",
     "status": "ready"
    },
    {
     "name": "Vercel",
     "what": "Hosts websites and preview links",
     "status": "needs account"
    },
    {
     "name": "Playwright",
     "what": "Drives a real browser for tests",
     "status": "ready"
    },
    {
     "name": "Codex",
     "what": "A second model to review code",
     "status": "ready"
    },
    {
     "name": "Claude HUD",
     "what": "Status line for Claude Code sessions",
     "status": "ready"
    },
    {
     "name": "Context7",
     "what": "Current library documentation",
     "status": "ready"
    },
    {
     "name": "Sentry",
     "what": "Tracks errors in a live app",
     "status": "needs account"
    }
   ],
   "ready": 8
  },
  {
   "id": "design",
   "name": "Design and animate",
   "items": [
    {
     "name": "Figma",
     "what": "Design files and components",
     "status": "needs account"
    },
    {
     "name": "UI UX Pro Max",
     "what": "Layout, type and colour guidance",
     "status": "ready"
    },
    {
     "name": "Impeccable",
     "what": "Design critique and polish",
     "status": "ready"
    },
    {
     "name": "taste-skill",
     "what": "Art direction for web pages",
     "status": "ready"
    },
    {
     "name": "emil-design-eng",
     "what": "Interaction and motion detail",
     "status": "ready"
    },
    {
     "name": "HyperFrames",
     "what": "HTML scenes rendered to video",
     "status": "ready"
    },
    {
     "name": "Remotion",
     "what": "Video built from React components",
     "status": "ready"
    },
    {
     "name": "FFmpeg",
     "what": "Cuts, joins and converts video",
     "status": "ready"
    },
    {
     "name": "Higgsfield",
     "what": "Generated video clips",
     "status": "needs account"
    },
    {
     "name": "axe-core",
     "what": "Automated accessibility checks",
     "status": "ready"
    }
   ],
   "ready": 8
  },
  {
   "id": "grow",
   "name": "Research and grow",
   "items": [
    {
     "name": "Perplexity",
     "what": "Web research with sources",
     "status": "needs account"
    },
    {
     "name": "Claude in Chrome",
     "what": "Works in your own Chrome browser",
     "status": "ready"
    },
    {
     "name": "Firecrawl",
     "what": "Turns websites into clean text",
     "status": "needs account"
    },
    {
     "name": "Apify",
     "what": "Collects structured data from websites",
     "status": "needs account"
    },
    {
     "name": "last30days",
     "what": "What changed on a topic this month",
     "status": "ready"
    },
    {
     "name": "Google Gemini",
     "what": "A model that can watch video",
     "status": "needs account"
    },
    {
     "name": "humanizer",
     "what": "Rewrites stiff machine-sounding text",
     "status": "ready"
    },
    {
     "name": "Metricool",
     "what": "Schedules and measures social posts",
     "status": "needs account"
    },
    {
     "name": "Apollo",
     "what": "Business contact search",
     "status": "needs account"
    },
    {
     "name": "Windsor.ai",
     "what": "Joins marketing data sources",
     "status": "needs account"
    }
   ],
   "ready": 3
  },
  {
   "id": "make",
   "name": "Create and produce",
   "items": [
    {
     "name": "GPT Image",
     "what": "Generated images",
     "status": "needs account"
    },
    {
     "name": "Nano Banana",
     "what": "Photo edits from written instructions",
     "status": "needs account"
    },
    {
     "name": "ElevenLabs",
     "what": "Generated voiceover",
     "status": "needs account"
    },
    {
     "name": "Puppeteer",
     "what": "Screenshots and graphics from HTML",
     "status": "ready"
    },
    {
     "name": "Google Drive",
     "what": "File storage",
     "status": "needs account"
    },
    {
     "name": "Granola",
     "what": "Meeting notes",
     "status": "needs account"
    },
    {
     "name": "Whisper",
     "what": "Speech to text",
     "status": "not installed"
    },
    {
     "name": "Python",
     "what": "Data cleaning, charts and reports",
     "status": "ready"
    },
    {
     "name": "Canva",
     "what": "Templates and social graphics",
     "status": "needs account"
    },
    {
     "name": "Gamma",
     "what": "Generated slide decks",
     "status": "needs account"
    }
   ],
   "ready": 2
  },
  {
   "id": "run",
   "name": "Operate and automate",
   "items": [
    {
     "name": "Notion",
     "what": "Plans, notes and procedures",
     "status": "needs account"
    },
    {
     "name": "Gmail",
     "what": "Email",
     "status": "needs account"
    },
    {
     "name": "Google Calendar",
     "what": "Calendar",
     "status": "needs account"
    },
    {
     "name": "Slack",
     "what": "Team chat",
     "status": "needs account"
    },
    {
     "name": "Zapier",
     "what": "Connects apps and runs actions",
     "status": "needs account"
    },
    {
     "name": "caveman",
     "what": "Shortens replies to save output",
     "status": "ready"
    },
    {
     "name": "find-skills",
     "what": "Finds skills for a task",
     "status": "ready"
    },
    {
     "name": "Node.js",
     "what": "Runs JavaScript tools and scripts",
     "status": "ready"
    },
    {
     "name": "Ollama",
     "what": "Runs open models on this machine",
     "status": "not installed"
    },
    {
     "name": "n8n",
     "what": "Self-hosted automation flows",
     "status": "not installed"
    }
   ],
   "ready": 3
  }
 ],
 "run": {
  "games": 487,
  "later": 244
 }
};
