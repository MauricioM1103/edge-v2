"""The app's look: a tote board with paper tickets.

Loaded last, so the tokens here decide every colour and face in the app.

Two materials:
  the board   dark navy, full-width lines, hairlines, large condensed prices
  the ticket  a paper stub lifted out of the board. A ticket always means the
              agent took the pick; nothing else in the app is paper.

Amber is the one accent (the board's lamps and numerals). Green and red are
kept for money won and lost, and for a pass.
"""

FONT_LINK = (
    '<link rel="preconnect" href="https://fonts.googleapis.com">'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
    '<link href="https://fonts.googleapis.com/css2?'
    'family=Big+Shoulders+Display:wght@600;700;800&'
    'family=Sofia+Sans:wght@400;500;600;700&'
    'family=Material+Symbols+Rounded:opsz,wght,FILL,GRAD@24,400,0,0&'
    'display=swap" rel="stylesheet">'
)

TOTE_CSS = r"""
<style>
:root{
  --bg:#0D1A2B; --surface:#112238; --card:#132640; --card-elev:#182E4C; --well:#091322;
  --rule:#223650; --rule-strong:#33507A;
  --ink:#E8EDF5; --ink-dim:#C4D0E2; --muted:#9FB0C8; --muted-dim:#7F93B0;
  --accent:#FFB84D; --accent-ink:#1A1305;
  --good:#5BD68F; --warn:#FFB84D; --bad:#FF7A6E; --info:#8DB8FF; --live:#FF6B5E; --chip:#1B3150;
  --card-shadow:none; --tile-ink:#FFFFFF;
  --paper:#F3EFE4; --paper-ink:#16202E; --paper-dim:#333D4B; --paper-muted:#55606F;
  --paper-rule:#D6CFBD; --paper-perf:#B9B2A0; --paper-good:#0B7A43; --paper-bad:#B3261E;
  --f-display:"Big Shoulders Display","Sofia Sans",sans-serif;
  --f-body:"Sofia Sans",-apple-system,"Segoe UI",sans-serif;
  --r-sm:4px; --r-md:5px;
}
body, .stApp{ font-variant-numeric:tabular-nums; }
.stApp, [data-testid="stAppViewContainer"]{ background:var(--bg) !important; }
[data-testid="stHeader"]{ background:transparent !important; }
[data-testid="stSidebar"]{ background:var(--well) !important; border-right:1px solid var(--rule); }
::selection{ background:var(--accent); color:var(--accent-ink); }
:focus-visible{ outline:2px solid var(--accent); outline-offset:2px; }

/* square the corners app-wide: the board is ruled, not carded */
.metric-grid, .kpi-strip, .board-wrap, .calc-wrap, .rail-card, .dcard, .dtable, .passed, .proof, .hint,
.desk-empty-card, table.ledger, .game-card{ border-radius:var(--r-md) !important; }

/* ---------- top bar ---------- */
.topbar-brand .mark{ display:none; }
.topbar-brand .name{ font-family:var(--f-display); font-weight:800; font-size:30px; line-height:.9; letter-spacing:.01em; text-transform:uppercase; }
.topbar-brand .name i{ display:none; }
.topbar-rule{ display:block !important; height:3px; background:var(--accent); margin:8px 0 14px; }
/* 16px down: hosted, Streamlit's Fork button covers the top right corner to 44px */
.topbar-clock{ position:relative; top:16px; font-family:var(--f-body); font-size:12.5px; color:var(--muted); }
.topbar-clock .date{ color:var(--muted); }

/* a scene sizes its own frame; the box around it follows. Never lock the box itself: Streamlit hands it to the next page. */
[data-testid="stElementContainer"]:has(> iframe[data-fit]){ height:auto !important; flex:0 0 auto !important; }

/* page tabs: flat, underlined when current */
.st-key-nav_page [data-testid="stButtonGroup"]{ background:transparent; border:0; border-radius:0; padding:0; gap:0 !important; }
.st-key-nav_page [data-testid="stButtonGroup"] button{
  border-radius:0 !important; padding:10px 9px !important; min-height:40px !important;
  font-family:var(--f-body) !important; font-size:13.5px !important; font-weight:600 !important; color:var(--muted) !important;
  box-shadow:inset 0 -3px 0 transparent; transition:color .12s ease, box-shadow .12s ease;
}
.st-key-nav_page [data-testid="stButtonGroup"] button:hover{ color:var(--ink) !important; background:transparent !important; }
.st-key-nav_page [data-testid="stButtonGroup"] button[aria-checked="true"],
.st-key-nav_page [data-testid="stButtonGroup"] button[kind="segmented_controlActive"]{
  color:var(--accent) !important; background:transparent !important; box-shadow:inset 0 -3px 0 var(--accent) !important;
}
/* other segmented controls: squared, amber when on */
[data-testid="stButtonGroup"]{ border-radius:var(--r-md); }
[data-testid="stButtonGroup"] button{ border-radius:var(--r-sm) !important; }
[data-testid="stButtonGroup"] button[aria-checked="true"],
[data-testid="stButtonGroup"] button[kind="segmented_controlActive"]{ background:var(--ink) !important; color:var(--bg) !important; }
[data-testid="stButtonGroup"] button[aria-checked="true"] *,
[data-testid="stButtonGroup"] button[kind="segmented_controlActive"] *{ color:inherit !important; }
.st-key-nav_page [data-testid="stButtonGroup"] button[aria-checked="true"] *,
.st-key-nav_page [data-testid="stButtonGroup"] button[kind="segmented_controlActive"] *{ color:var(--accent) !important; }

/* st.tabs */
[data-testid="stTabs"] [data-baseweb="tab-list"]{ gap:0; border-bottom:1px solid var(--rule); }
[data-testid="stTabs"] button[data-baseweb="tab"]{ padding:12px 16px; min-height:44px; color:var(--muted); font-weight:600; }
[data-testid="stTabs"] button[data-baseweb="tab"][aria-selected="true"]{ color:var(--accent); }
[data-testid="stTabs"] [data-baseweb="tab-highlight"]{ background:var(--accent); height:3px; }
[data-testid="stTabs"] [data-baseweb="tab-border"]{ background:transparent; }

/* ---------- shared pieces ---------- */
.hint{ background:var(--surface); border:1px solid var(--rule); border-left:3px solid var(--rule-strong); color:var(--ink-dim); }
.hint.warn{ border-left-color:var(--accent); } .hint.err{ border-left-color:var(--bad); }
.kpi-strip, .metric-grid{ background:transparent !important; border:0 !important; border-top:1px solid var(--rule) !important; border-bottom:1px solid var(--rule) !important; border-radius:0 !important; }
.kpi-strip .kpi, .metric-card{ background:transparent !important; flex-direction:column-reverse !important; gap:3px !important; }
.kpi-strip .v, .metric-card .value, .metric-card .v{ font-family:var(--f-display) !important; font-weight:800 !important; font-size:30px !important; line-height:1 !important; color:var(--accent) !important; letter-spacing:.01em; }
.metric-card .value.good, .kpi-strip .v.up{ color:var(--good) !important; } .metric-card .value.bad, .kpi-strip .v.bad{ color:var(--bad) !important; }
.kpi-strip .k, .kpi-strip .l, .metric-card .label{ font-family:var(--f-body) !important; text-transform:none !important; letter-spacing:0 !important; font-size:12.5px !important; color:var(--muted) !important; }

/* ---------- the ticket (paper) ---------- */
.ticket{
  --ink:var(--paper-ink); --ink-dim:var(--paper-dim); --muted:var(--paper-muted); --muted-dim:var(--paper-muted);
  --rule:var(--paper-rule); --rule-strong:var(--paper-perf); --card:var(--paper); --chip:#E6E0D0;
  --good:var(--paper-good); --bad:var(--paper-bad); --accent:var(--paper-ink); --accent-ink:var(--paper);
  position:relative; display:grid; grid-template-columns:minmax(0,1fr) 132px;
  background:var(--paper); color:var(--paper-ink); border:0; border-radius:var(--r-md); padding:0;
}
.ticket::before, .ticket::after{ content:""; position:absolute; right:125px; width:14px; height:14px; border-radius:50%; background:var(--bg); }
.ticket::before{ top:-7px; } .ticket::after{ bottom:-7px; }
.tk-main{ padding:13px 16px 14px; min-width:0; }
.tk-lg{ font-size:12.5px; font-weight:600; color:var(--paper-muted); }
.tk-pick{ font-family:var(--f-display); font-weight:800; font-size:30px; line-height:1.05; letter-spacing:.01em; text-transform:uppercase; color:var(--paper-ink); margin:2px 0 1px; overflow-wrap:anywhere; }
.tk-gm{ font-size:14px; color:var(--paper-dim); }
.tk-facts{ margin-top:7px; font-size:12.5px; color:var(--paper-muted); display:flex; flex-wrap:wrap; gap:2px 14px; }
.tk-facts b{ color:var(--paper-ink); font-weight:700; }
.tk-facts .good b{ color:var(--paper-good); }
.tk-stub{ border-left:2px dashed var(--paper-perf); padding:12px 10px; text-align:center; display:flex; flex-direction:column; justify-content:center; min-width:0; }
.tk-px{ font-family:var(--f-display); font-weight:800; font-size:44px; line-height:.9; color:var(--paper-ink); }
.tk-bk{ font-size:12px; color:var(--paper-muted); margin-top:4px; overflow-wrap:anywhere; }
.tk-st{ margin-top:8px; font-weight:700; font-size:13px; background:var(--paper-ink); color:#FFB84D; border-radius:var(--r-sm); padding:5px 6px; }
.ticket .pips{ margin-top:7px; justify-content:center; }
.ticket .pips i.on{ background:var(--paper-ink); } .ticket .pips i{ background:var(--paper-perf); }
.ticket .tk-why{ grid-column:1 / -1; margin:0; padding:0 16px; border-top:1px dashed var(--paper-perf); }
.ticket .tk-why summary{ padding:12px 0; min-height:44px; display:flex; align-items:center; font-family:var(--f-body); font-size:13px; font-weight:600; color:var(--paper-dim); }
.ticket .tk-why summary::before{ font-family:var(--f-body); color:var(--paper-ink); font-weight:700; }
.ticket .tk-why p{ font-size:14px; }
.ticket .trail{ margin:4px 0 14px; }
.ticket .tr-node{ font-family:var(--f-body); }
.ticket .tr-pass .tr-node{ background:var(--paper-good); border-color:var(--paper-good); color:#fff; }
.ticket .tr-pass::before{ background:var(--paper-good); }
.ticket .tr-label{ font-family:var(--f-body); } .ticket .tr-detail{ font-size:11.5px; }
.ticket .checks{ border-radius:var(--r-sm); }
.ticket .ck-lean{ font-family:var(--f-body); text-transform:none; letter-spacing:0; font-size:12px; }
.tickets{ display:grid; grid-template-columns:repeat(auto-fill, minmax(min(100%, 430px), 1fr)); gap:16px 14px; margin-top:14px; align-items:start; }

/* ---------- the board line ---------- */
.bd{ border-bottom:1px solid var(--rule); }
.bd-sep{ display:flex; justify-content:space-between; gap:12px; padding:14px 2px 9px; font-size:13px; color:var(--muted); border-top:1px solid var(--rule); }
.bd-sep b{ color:var(--ink); font-weight:600; }
.bd-line{ display:grid; grid-template-columns:8px minmax(0,1fr) auto; border-top:1px solid var(--rule); min-height:80px; }
.bd-lamp{ background:var(--rule-strong); }
.bd-line.pass .bd-lamp{ background:var(--bad); }
.bd-line.won .bd-lamp{ background:var(--good); } .bd-line.lost .bd-lamp{ background:var(--bad); }
.bd-txt{ padding:11px 14px; min-width:0; }
.bd-lg{ font-size:12.5px; color:var(--muted); }
.bd-pick{ font-family:var(--f-display); font-weight:700; font-size:26px; line-height:1.05; letter-spacing:.01em; text-transform:uppercase; color:var(--ink); margin:1px 0; overflow-wrap:anywhere; }
.bd-gm{ font-size:13.5px; color:var(--ink-dim); display:flex; flex-wrap:wrap; align-items:center; gap:4px 8px; }
.bd-gm .why{ color:var(--muted); }
.bd-odds{ background:var(--well); padding:10px 16px; text-align:right; display:flex; flex-direction:column; justify-content:center; min-width:118px; }
.bd-px{ font-family:var(--f-display); font-weight:800; font-size:40px; line-height:.9; color:var(--ink); }
.bd-line.pass .bd-px, .bd-line.settled .bd-px{ color:var(--muted-dim); }
.bd-sub{ font-size:12.5px; color:var(--muted); margin-top:5px; overflow-wrap:anywhere; }
.bd-sub .good{ font-weight:700; }
.bd-edge{ font-weight:600; }
.bd-line.watch .bd-sub .bad, .bd-line.watch .bd-sub .muted{ color:var(--muted) !important; }
.bd-fair{ display:none; }
.bd-tickets{ display:grid; gap:16px; margin:6px 0 18px; }
/* an edge with no stake behind it is a line, not a ticket: it takes the full row, never a ticket's column */
.bd-tickets > .bd-line{ grid-column:1 / -1; }
.ticket .bd-bar, .bd-fair .bd-bar{ display:flex; height:6px; background:var(--rule); margin:8px 0 5px; max-width:260px; }
.bd-bar i{ display:block; background:var(--muted-dim); } .bd-bar u{ display:block; background:var(--good); }
.bd-nums{ font-size:12.5px; color:var(--muted); display:flex; gap:14px; }
.bd-line .team-chip, .ticket .team-chip{ border-radius:3px; }
@media (min-width: 900px){
  .bd-line{ grid-template-columns:8px minmax(0,1fr) 250px 200px; }
  .bd-fair{ display:flex; flex-direction:column; justify-content:center; padding:10px 16px; border-left:1px solid var(--rule); }
  .bd-tickets{ grid-template-columns:repeat(auto-fill, minmax(430px, 1fr)); }
}
@media (hover:hover){ .bd-line:hover{ background:var(--surface); } }

/* ---------- Desk ---------- */
.desk-head{ padding:6px 0 0; border-bottom:0; margin-bottom:0; align-items:flex-end; }
.desk-eyebrow{ display:none; }
.desk-head .dh1{ font-family:var(--f-display); font-weight:800; font-size:54px; line-height:.92; letter-spacing:.01em; text-transform:uppercase; }
.desk-head .dh1 .dh-date{ font-family:var(--f-body); font-size:15px; text-transform:none; font-weight:500; color:var(--muted); }
.desk-sub{ font-size:15px; color:var(--ink-dim); }
.desk-stats{ gap:0; border-top:1px solid var(--rule); border-bottom:1px solid var(--rule); width:100%; margin-top:16px; display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); }
.desk-stats div{ padding:12px 16px; border-right:1px solid var(--rule); min-width:0; display:flex; flex-direction:column-reverse; }
.desk-stats div:last-child{ border-right:0; }
.desk-stats dt{ font-family:var(--f-body); font-size:12.5px; letter-spacing:0; text-transform:none; color:var(--muted); margin:3px 0 0; }
.desk-stats dd{ font-family:var(--f-display); font-weight:800; font-size:36px; line-height:1; color:var(--accent); }
.desk-stats dd.good{ color:var(--good) !important; } .desk-stats dd.bad{ color:var(--bad) !important; }

.proof{ border:0; border-radius:0 !important; background:transparent; padding:16px 0 4px; }
.pf-title{ font-family:var(--f-body); font-size:15px; font-weight:700; }
.pf-sub{ font-size:13px; }
.pf-verdict{ font-family:var(--f-body); font-size:12.5px; letter-spacing:0; text-transform:none; border-radius:var(--r-sm); background:var(--chip); color:var(--ink-dim); }
.pf-nums b{ font-family:var(--f-display); font-weight:800; font-size:28px; line-height:1; }
.pf-nums span{ font-size:12.5px; }
.pf-line, .pf-none{ font-size:13.5px; max-width:68ch; }
.rl-track{ border-radius:0; background:var(--card-elev); height:10px; }
.rl-band{ border-radius:0; background:repeating-linear-gradient(90deg, var(--rule-strong) 0 3px, transparent 3px 6px); }
.rl-zero{ background:var(--muted-dim); }
.rl-mark{ border-radius:0; background:var(--accent); }
.proof-ahead .rl-mark{ background:var(--good); } .proof-behind .rl-mark{ background:var(--bad); }
.rl-mark span, .rl-scale span{ font-family:var(--f-body); font-size:12.5px; }

.dcard, .dtable{ border:0; border-top:1px solid var(--rule); border-radius:0 !important; background:transparent; padding:18px 0 8px; margin-top:22px; }
.dcard .dh4, .dtable .dh4, .passed .dh4{ font-family:var(--f-body); font-size:15px; font-weight:700; }
.dcard .dh4 span{ font-family:var(--f-body); font-size:13px; }
.funnel li{ font-size:13.5px; } .fn-bar{ border-radius:0; background:var(--card-elev); } .fn-bar i{ border-radius:0; }
.fn-left, .fn-cut{ font-family:var(--f-body); font-size:13.5px; }
.dtable table{ font-size:13.5px; }
.dtable thead th{ font-family:var(--f-body); font-size:12.5px; letter-spacing:0; text-transform:none; }
.dtable td{ font-family:var(--f-body); }
.eq-tick{ font-family:var(--f-body); font-size:12px; }
.desk-note{ font-size:13px; }
.desk-empty-card{ border:1px dashed var(--rule-strong); background:transparent; }
.desk-empty-card .dh3{ font-family:var(--f-display); font-weight:800; font-size:30px; text-transform:uppercase; letter-spacing:.01em; }

.passed{ border:0; border-radius:0 !important; background:transparent; margin-top:8px; overflow:visible; }
.passed .dh4{ padding:14px 2px 9px; border-bottom:0; border-top:1px solid var(--rule); font-size:13px; font-weight:400; }
.passed .dh4 span{ font-family:var(--f-body); font-size:13px; }
.passed li{ grid-template-columns:minmax(0,1fr) auto; gap:0; padding:0; border-bottom:0; border-top:1px solid var(--rule); border-left:8px solid var(--bad); min-height:74px; font-size:13.5px; }
.passed li.ps-more{ border-left-color:var(--rule-strong); padding:12px 14px; min-height:0; }
.ps-pick{ padding:10px 14px; min-width:0; }
.ps-pick b{ font-family:var(--f-display); font-weight:700; font-size:24px; line-height:1.05; text-transform:uppercase; letter-spacing:.01em; }
.ps-pick span{ font-size:12.5px; white-space:normal; }
.ps-pick .ps-why{ display:block; margin-top:3px; color:var(--ink-dim); font-size:13.5px; }
.ps-odds{ background:var(--well); padding:10px 16px; text-align:right; min-width:118px; display:flex; flex-direction:column; justify-content:center; }
.ps-odds b{ font-family:var(--f-display); font-weight:800; font-size:34px; line-height:.9; color:var(--muted-dim); }
.ps-odds span{ font-size:12.5px; color:var(--muted); margin-top:5px; }

/* the pinned "on the card" bar */
.slipbar{
  position:fixed; z-index:60; left:50%; transform:translateX(-50%); bottom:14px; width:min(560px, calc(100vw - 28px));
  background:var(--accent); color:var(--accent-ink); border-radius:var(--r-md);
  padding:10px 18px; display:flex; justify-content:space-between; align-items:center; gap:14px; font-weight:700; font-size:14px;
  box-shadow:0 10px 30px rgba(3,9,18,.55);
}
.slipbar b{ font-family:var(--f-display); font-weight:800; font-size:28px; line-height:1; letter-spacing:.01em; white-space:nowrap; }
.slip-room{ height:76px; }

/* ---------- Board header ---------- */
.board-hero-head .board-title h3, .board-title{ font-family:var(--f-display) !important; }
.board-hero-head h3{ font-size:34px !important; font-weight:800 !important; text-transform:uppercase; letter-spacing:.01em !important; line-height:1 !important; }
.board-count{ font-family:var(--f-body) !important; font-size:13px !important; text-transform:none !important; letter-spacing:0 !important; background:transparent !important; border:0 !important; color:var(--muted) !important; padding:0 !important; }

/* ---------- loader ---------- */
.edge-loader-mark{ display:none; }
.edge-loader-title{ font-family:var(--f-display); font-weight:800; font-size:44px; text-transform:uppercase; letter-spacing:.01em; line-height:1; }
.edge-loader-sub{ font-size:13.5px; }
.edge-loader-track{ border-radius:0; height:3px; } .edge-loader-track i{ border-radius:0; background:var(--accent); animation:none; }
.edge-loader-steps{ font-size:12.5px; color:var(--muted); }
.edge-loader-sk{ border-radius:0; height:40px; background:var(--surface); border-left:8px solid var(--rule-strong); animation:edgeBreathe 1.4s ease-in-out infinite; }
.edge-loader-sk:nth-child(2n){ animation-delay:.2s; }

/* ---------- phone ---------- */
@media (max-width: 760px){
  section.main > div.block-container, [data-testid="stMainBlockContainer"]{ padding-left:14px !important; padding-right:14px !important; padding-bottom:150px !important; }
  /* page tabs pinned to the bottom edge */
  .st-key-nav_page{ position:fixed; left:0; right:0; bottom:0; z-index:70; background:var(--well); border-top:1px solid var(--rule); padding:0 4px env(safe-area-inset-bottom) 54px; width:auto !important; }
  .st-key-nav_page [data-testid="stButtonGroup"]{ width:100%; overflow-x:auto; }
  .st-key-nav_page [data-testid="stButtonGroup"] button{ padding:14px 14px 15px !important; min-height:50px !important; font-size:13px !important; box-shadow:inset 0 3px 0 transparent; }
  .st-key-nav_page [data-testid="stButtonGroup"] button[aria-checked="true"],
  .st-key-nav_page [data-testid="stButtonGroup"] button[kind="segmented_controlActive"]{ box-shadow:inset 0 3px 0 var(--accent) !important; }
  .slipbar{ bottom:calc(58px + env(safe-area-inset-bottom)); width:calc(100vw - 16px); padding:9px 14px; }
  .slipbar b{ font-size:24px; }
  .bd-sub .bk-ref, .tk-bk .bk-ref{ display:none; } .bd-edge{ display:block; margin-top:2px; }
  /* the settings opener becomes the first slot of the tab bar */
  .stApp [data-testid="stExpandSidebarButton"], .stApp [data-testid="collapsedControl"], .stApp [data-testid="stSidebarCollapsedControl"],
  .stApp button[aria-label="Expand sidebar"], .stApp button[aria-label*="idebar" i][kind="headerNoPadding"]{
    top:auto !important; bottom:calc(3px + env(safe-area-inset-bottom)) !important; left:4px !important; right:auto !important;
    min-width:44px !important; width:44px !important; min-height:44px !important; padding:0 !important; border-radius:var(--r-md) !important;
  }
  .desk-head .dh1{ font-size:44px; } .desk-head .dh1 .dh-date{ display:block; margin:8px 0 0; }
  .desk-stats{ grid-template-columns:repeat(2,minmax(0,1fr)); }
  .desk-stats div:nth-child(2n){ border-right:0; }
  .desk-stats div:nth-child(n+3){ border-top:1px solid var(--rule); }
  .desk-stats dd{ font-size:32px; }
  .kpi-strip .v{ font-size:26px !important; }
  .ticket{ grid-template-columns:minmax(0,1fr) 112px; }
  .ticket::before, .ticket::after{ right:105px; }
  .tk-pick{ font-size:27px; } .tk-px{ font-size:40px; }
  .ticket .trail{ grid-auto-flow:row; }
  .bd-line{ grid-template-columns:8px minmax(0,1fr) 124px; } .passed li{ grid-template-columns:minmax(0,1fr) 124px; }
  .bd-px{ font-size:36px; } .bd-odds, .ps-odds{ min-width:0; padding:10px 12px; }
  .bd-pick{ font-size:24px; }
}
/* ---------- in-play tickets ----------
   A pick logged before the game keeps its ticket once the game starts. The
   strip under the matchup is board material on the paper: clock, score, and
   whether the pick is ahead. */
.tk-livehead{ font-size:14px; font-weight:700; color:var(--ink); margin:16px 0 0; display:flex; align-items:center; gap:8px; }
.tk-livehead::before{ content:""; width:8px; height:8px; border-radius:50%; background:var(--live); }
.tk-livehead span{ color:var(--muted); font-weight:500; }
.tk-liveset{ margin-bottom:6px; }
.tk-now{ margin-top:10px; display:flex; flex-wrap:wrap; align-items:center; gap:4px 10px; padding:7px 10px; background:var(--paper-ink); color:#E8EDF5; border-radius:var(--r-sm); font-size:13px; line-height:1.2; }
.tk-now b{ font-weight:600; }
.tk-lamp{ flex:none; width:8px; height:8px; border-radius:50%; background:#FF6B5E; }
.tk-score{ font-family:var(--f-display); font-weight:800; font-size:21px; line-height:1; letter-spacing:.01em; color:#FFB84D; }
.tk-stand{ margin-left:auto; font-style:normal; font-weight:700; font-size:12.5px; padding:3px 8px; border-radius:3px; background:#3A4658; color:#E8EDF5; }
.is-ahead .tk-stand{ background:#5BD68F; color:#06200F; } .is-behind .tk-stand{ background:#FF7A6E; color:#2A0906; }
.ph-final .tk-lamp, .ph-wait .tk-lamp, .ph-open .tk-lamp, .ph-done .tk-lamp{ background:#7F93B0; }

/* ---------- motion ----------
   Only where it tells you something: a press was heard, a reason opened,
   the card changed. Board lines never animate in: the Board redraws every
   30 seconds and the numbers on it are being read. */
:root{ --ease-out:cubic-bezier(0.23, 1, 0.32, 1); --ease-in-out:cubic-bezier(0.77, 0, 0.175, 1); }
/* press feedback */
.st-key-nav_page [data-testid="stButtonGroup"] button,
.stButton>button, .stDownloadButton>button{ transition:color .12s ease, box-shadow .12s ease, transform .12s var(--ease-out); }
.st-key-nav_page [data-testid="stButtonGroup"] button:active,
.stButton>button:active, .stDownloadButton>button:active{ transform:scale(.97); }
/* board line hover */
.bd-line{ transition:background-color .12s ease; }
/* a ticket's reasons open downward from the tear line */
.ticket .tk-why[open] > :not(summary){ animation:toteReveal .2s var(--ease-out) both; }
@keyframes toteReveal{ from{ opacity:0; transform:translateY(-6px); } }
/* the Desk's tickets are dealt once, in order */
.tickets > .ticket{ animation:toteDeal .24s var(--ease-out) both; }
.tickets > .ticket:nth-child(2){ animation-delay:.04s; } .tickets > .ticket:nth-child(3){ animation-delay:.08s; }
.tickets > .ticket:nth-child(4){ animation-delay:.12s; } .tickets > .ticket:nth-child(n+5){ animation-delay:.16s; }
@keyframes toteDeal{ from{ opacity:0; transform:translateY(10px); } }
/* the card bar rises from the edge it is pinned to (its own centring is kept) */
.slipbar{ animation:toteRise .28s var(--ease-out) both; }
@keyframes toteRise{ from{ opacity:0; translate:0 100%; } }
@keyframes toteFade{ from{ opacity:0; } }

/* the board comes to life: these play once when the Desk is drawn. The
   resting state of each is its final state, so nothing depends on them. */
/* digits roll up to their number (markup from ui/motion.py). When a score
   changes in place, the same strip slides from the old digit to the new. */
.rn-sr{ position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); white-space:nowrap; }
.rn-vis{ user-select:none; }
.reel{ display:inline-block; height:1em; line-height:1; overflow:hidden; vertical-align:top; text-align:center; }
.dh1 .reel{ margin-block:-.04em; }
.reel > span{ display:block; transition:transform .6s var(--ease-in-out); animation:toteRoll .7s var(--ease-in-out) both; }
@keyframes toteRoll{ from{ transform:translateY(0); } }
/* the amber rule draws across; the four numbers settle in order */
.topbar-rule{ transform-origin:left; animation:toteDraw .5s var(--ease-out) both; }
@keyframes toteDraw{ from{ transform:scaleX(0); } }
.desk-stats > div{ animation:toteSettle .26s var(--ease-out) both; }
.desk-stats > div:nth-child(2){ animation-delay:.04s; } .desk-stats > div:nth-child(3){ animation-delay:.08s; }
.desk-stats > div:nth-child(4){ animation-delay:.12s; }
@keyframes toteSettle{ from{ opacity:0; transform:translateY(6px); } }
/* price, then stake, are stamped on each ticket just after it is dealt */
.tickets > .ticket .tk-px, .tickets > .ticket .tk-st{ animation:toteStamp .22s var(--ease-out) both; animation-delay:calc(var(--dealt, .24s) + var(--after, 0s)); }
.tickets > .ticket .tk-st{ --after:.1s; }
.tickets > .ticket:nth-child(2){ --dealt:.28s; } .tickets > .ticket:nth-child(3){ --dealt:.32s; }
.tickets > .ticket:nth-child(4){ --dealt:.36s; } .tickets > .ticket:nth-child(n+5){ --dealt:.4s; }
@keyframes toteStamp{ from{ opacity:0; transform:scale(1.18); } }
/* the marker on the luck ruler lands on its value */
.rl-mark{ animation:toteLand .5s var(--ease-out) .15s both; }
@keyframes toteLand{ from{ opacity:0; transform:translateX(-24px); } }
/* in play: the lamp rings while the game is on, and ahead / behind changes colour, not place */
.ph-live .tk-lamp, .tk-livehead::before{ animation:toteRing 1.8s ease-out infinite; }
@keyframes toteRing{ 0%{ box-shadow:0 0 0 0 rgba(255,107,94,.65); } 70%{ box-shadow:0 0 0 7px rgba(255,107,94,0); } 100%{ box-shadow:0 0 0 0 rgba(255,107,94,0); } }
.tk-stand{ transition:background-color .3s ease, color .3s ease; }

@media (prefers-reduced-motion: reduce){
  .ticket .tk-why[open] > :not(summary), .tickets > .ticket, .slipbar{ animation-name:toteFade; animation-delay:0s; }
  .stButton>button, .stDownloadButton>button, .bd-line{ transition:none; }
  .st-key-nav_page [data-testid="stButtonGroup"] button:active, .stButton>button:active, .stDownloadButton>button:active{ transform:none; }
  .edge-loader-sk{ animation:none; }
  .st-key-nav_page [data-testid="stButtonGroup"] button{ transition:none; }
  .reel > span, .topbar-rule, .ph-live .tk-lamp, .tk-livehead::before{ animation:none; transition:none; }
  .desk-stats > div, .tickets > .ticket .tk-px, .tickets > .ticket .tk-st, .rl-mark{ animation-name:toteFade; animation-delay:0s; }
  .tk-stand{ transition:none; }
}
</style>
"""

# Streamlit Community Cloud pins its own badges over the bottom-right corner of
# a hosted app; on a phone the tab bar keeps clear of them. Opened with ?embed=true
# the badges are not drawn, so the tab bar takes the full width again.
HOSTED_CSS = """
<style>
@media (max-width:760px){ .stApp:not(.streamlit-embedded) .st-key-nav_page{ padding-right:128px !important; } }
</style>
"""

