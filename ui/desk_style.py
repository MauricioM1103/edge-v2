"""Styles for the v3 Desk. Uses the app's own tokens (ui/style.py) so both themes work."""

DESK_CSS = r"""
.desk-head{display:flex;justify-content:space-between;align-items:flex-end;gap:32px;flex-wrap:wrap;
  padding:18px 0 20px;border-bottom:1px solid var(--rule);margin-bottom:20px}
.desk-eyebrow{font:500 11px/1 "Sofia Sans",monospace;letter-spacing:.14em;text-transform:uppercase;color:var(--accent);margin:0 0 10px}
.desk-head .dh1{font:700 40px/1.02 "Sofia Sans","Sofia Sans",sans-serif;letter-spacing:-.03em;color:var(--ink);margin:0;padding:0}
.desk-head .dh1 .dh-date{display:inline-block;margin-left:14px;font:500 15px/1 "Sofia Sans",sans-serif;letter-spacing:0;color:var(--muted)}
.desk-sub{margin:10px 0 0;color:var(--ink-dim);font-size:14px;max-width:62ch}
.desk-stats{display:flex;gap:28px;margin:0}
.desk-stats div{min-width:84px}
.desk-stats dt{font:500 10.5px/1 "Sofia Sans",monospace;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);margin-bottom:7px}
.desk-stats dd{margin:0;font:600 22px/1 "Sofia Sans",monospace;color:var(--ink);font-variant-numeric:tabular-nums}

/* ---- proof: result against the no-edge band ---- */
.proof{border:1px solid var(--rule);border-radius:14px;padding:18px 20px 16px;background:var(--card);height:100%}
.pf-head{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap;margin-bottom:14px}
.pf-title{font:600 14px/1.2 "Sofia Sans",sans-serif;color:var(--ink)}
.pf-sub{font-size:12.5px;color:var(--muted)}
.pf-verdict{margin-left:auto;font:600 11px/1 "Sofia Sans",monospace;letter-spacing:.08em;text-transform:uppercase;
  padding:6px 9px;border-radius:6px;background:var(--chip);color:var(--ink-dim)}
.proof-ahead .pf-verdict{background:color-mix(in oklab,var(--good) 16%,transparent);color:var(--good)}
.proof-behind .pf-verdict{background:color-mix(in oklab,var(--bad) 14%,transparent);color:var(--bad)}
.proof-luck .pf-verdict{background:color-mix(in oklab,var(--warn) 16%,transparent);color:var(--warn)}
.pf-nums{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin-bottom:18px}
.pf-nums b{display:block;font:600 21px/1.1 "Sofia Sans",monospace;color:var(--ink);font-variant-numeric:tabular-nums}
.pf-nums span{display:block;margin-top:5px;font-size:11.5px;color:var(--muted)}
.pf-line,.pf-none{margin:12px 0 0;font-size:12.5px;line-height:1.5;color:var(--ink-dim)}
.pf-none{margin-top:0}
.ruler{padding-top:22px}
.rl-track{position:relative;height:10px;border-radius:5px;background:var(--chip)}
.rl-band{position:absolute;top:0;bottom:0;border-radius:5px;
  background:repeating-linear-gradient(135deg,color-mix(in oklab,var(--muted) 34%,transparent) 0 5px,color-mix(in oklab,var(--muted) 16%,transparent) 5px 10px)}
.rl-zero{position:absolute;left:50%;top:-4px;bottom:-4px;width:1px;background:var(--rule-strong)}
.rl-mark{position:absolute;top:-5px;width:4px;height:20px;margin-left:-2px;border-radius:2px;background:var(--ink)}
.rl-mark span{position:absolute;bottom:23px;left:50%;transform:translateX(-50%);white-space:nowrap;
  font:600 11.5px/1 "Sofia Sans",monospace;color:var(--ink)}
.proof-ahead .rl-mark{background:var(--good)} .proof-behind .rl-mark{background:var(--bad)}
.rl-scale{position:relative;height:16px;margin-top:8px}
.rl-scale span{position:absolute;transform:translateX(-50%);font:500 10.5px/1 "Sofia Sans",monospace;color:var(--muted);white-space:nowrap}

/* ---- tickets ---- */
.tickets{display:grid;gap:14px;margin-top:6px}
.ticket{border:1px solid var(--rule);border-radius:14px;background:var(--card);padding:16px 20px 6px;
  border-left:3px solid var(--accent)}
.tk-head{display:flex;align-items:center;gap:12px;font:500 11px/1 "Sofia Sans",monospace;letter-spacing:.08em;
  text-transform:uppercase;color:var(--muted);margin-bottom:12px}
.tk-no{color:var(--accent);font-weight:600}
.tk-time{margin-left:auto;letter-spacing:.04em}
.tk-body{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:28px;align-items:center}
.tk-pick .dh3{font:700 22px/1.15 "Sofia Sans",sans-serif;letter-spacing:-.015em;color:var(--ink);margin:0;padding:0}
.tk-pick p{margin:5px 0 0;font-size:13px;color:var(--muted)}
.tk-price,.tk-stake{text-align:right}
.tk-price b,.tk-stake>b{display:block;font:600 24px/1 "Sofia Sans",monospace;color:var(--ink);font-variant-numeric:tabular-nums}
.tk-price span,.tk-dollars{display:block;margin-top:6px;font:500 11.5px/1 "Sofia Sans",monospace;color:var(--muted)}
.tk-stake>b{color:var(--accent)}
.pips{display:inline-flex;align-items:center;gap:3px;margin-top:8px}
.pips i{width:7px;height:7px;border-radius:50%;background:var(--rule-strong)}
.pips i.on{background:var(--accent)}
.pips b{margin-left:5px;font:500 10.5px/1 "Sofia Sans",monospace;color:var(--muted)}
.tk-line{display:flex;flex-wrap:wrap;gap:6px 22px;margin:14px 0 2px;padding-top:12px;border-top:1px dashed var(--rule);
  font-size:12.5px;color:var(--muted)}
.tk-line b{font:600 12.5px/1 "Sofia Sans",monospace;color:var(--ink-dim)}
.tk-line .good b{color:var(--good)}

/* ---- decision trail ---- */
.trail{list-style:none;margin:14px 0 4px;padding:0;display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:0}
.tr-step{position:relative;padding:0 6px;text-align:center;min-width:0}
.tr-step::before{content:"";position:absolute;top:10px;left:-50%;width:100%;height:2px;background:var(--rule-strong)}
.tr-step:first-child::before{display:none}
.tr-pass::before{background:var(--accent)}
.tr-node{position:relative;z-index:1;display:inline-grid;place-items:center;width:22px;height:22px;border-radius:50%;
  font:700 11px/1 "Sofia Sans",monospace;background:var(--card);border:2px solid var(--rule-strong);color:var(--muted)}
.tr-pass .tr-node{background:var(--accent);border-color:var(--accent);color:var(--accent-ink)}
.tr-fail .tr-node{background:var(--bad);border-color:var(--bad);color:#fff}
.tr-skip .tr-node{border-style:dashed}
.tr-label{display:block;margin-top:7px;font:600 11.5px/1.2 "Sofia Sans",sans-serif;color:var(--ink-dim)}
.tr-skip .tr-label{color:var(--muted)}
.tr-detail{display:block;margin-top:3px;font-size:10.5px;line-height:1.3;color:var(--muted);
  overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.tk-why{margin:10px -20px 0;padding:0 20px;border-top:1px solid var(--rule)}
.tk-why summary{cursor:pointer;padding:11px 0;font:500 12.5px/1 "Sofia Sans",sans-serif;color:var(--ink-dim);list-style:none}
.tk-why summary::-webkit-details-marker{display:none}
.tk-why summary::before{content:"+";display:inline-block;width:16px;font-family:"Sofia Sans",monospace;color:var(--accent)}
.tk-why[open] summary::before{content:"\2212"}
.tk-why summary:hover{color:var(--ink)}
.tk-why summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:4px}
.tk-why p{margin:0 0 12px;font-size:13px;line-height:1.6;color:var(--ink-dim);max-width:78ch}
.checks{list-style:none;margin:0 0 14px;padding:0;display:grid;gap:1px;background:var(--rule);border:1px solid var(--rule);border-radius:8px;overflow:hidden}
.ck{display:grid;grid-template-columns:120px 70px minmax(0,1fr);gap:12px;align-items:baseline;padding:8px 12px;background:var(--card);font-size:12.5px}
.ck-name{font-weight:600;color:var(--ink-dim)}
.ck-lean{font:600 10.5px/1 "Sofia Sans",monospace;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}
.ck-supports .ck-lean{color:var(--good)} .ck-contradicts .ck-lean{color:var(--bad)}
.ck-text{color:var(--muted)}

/* ---- cards, funnel ---- */
.dcard{border:1px solid var(--rule);border-radius:14px;background:var(--card);padding:18px 20px;margin-top:16px}
.dcard .dh4,.dtable .dh4,.passed .dh4{font:600 14px/1.2 "Sofia Sans",sans-serif;color:var(--ink);margin:0 0 14px;padding:0}
.dcard .dh4 span{margin-left:10px;font:400 12.5px/1 "Sofia Sans",sans-serif;color:var(--muted)}
.funnel{list-style:none;margin:0;padding:0;display:grid;gap:7px}
.funnel li{display:grid;grid-template-columns:170px minmax(0,1fr) 44px 44px;gap:12px;align-items:center;font-size:12.5px;color:var(--ink-dim)}
.fn-bar{height:14px;border-radius:4px;background:var(--chip);overflow:hidden}
.fn-bar i{display:block;height:100%;border-radius:4px;background:var(--accent);opacity:.85;min-width:2px}
.funnel li:first-child .fn-bar i{background:var(--muted);opacity:.5}
.fn-left{font:600 13px/1 "Sofia Sans",monospace;text-align:right;color:var(--ink)}
.fn-cut{font:500 11.5px/1 "Sofia Sans",monospace;text-align:right;color:var(--bad)}

/* ---- passed on ---- */
.passed{margin-top:16px;border:1px solid var(--rule);border-radius:14px;background:var(--card);overflow:hidden}
.passed .dh4{margin:0;padding:14px 20px;border-bottom:1px solid var(--rule);font-weight:500;color:var(--muted)}
.passed .dh4 b{color:var(--ink);font-weight:600}
.passed .dh4 span{float:right;font:600 12px/1.4 "Sofia Sans",monospace;color:var(--ink-dim)}
.passed ul{list-style:none;margin:0;padding:0}
.passed li{display:grid;grid-template-columns:minmax(0,1.3fr) 56px 76px minmax(0,1.2fr);gap:14px;align-items:center;
  padding:10px 20px;border-bottom:1px solid var(--rule);font-size:12.5px}
.passed li:last-child{border-bottom:0}
.ps-pick b{display:block;font-weight:600;color:var(--ink);font-size:13.5px}
.ps-pick span{display:block;margin-top:2px;color:var(--muted);font-size:11.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ps-price,.ps-gap{font:500 12.5px/1 "Sofia Sans",monospace;text-align:right;color:var(--ink-dim)}
.ps-why{color:var(--muted)}
.passed li.ps-more{display:block;color:var(--muted)}

/* ---- tables ---- */
.dtable{border:1px solid var(--rule);border-radius:14px;background:var(--card);padding:16px 20px 8px;margin-top:16px;overflow-x:auto}
.dtable table{width:100%;border-collapse:collapse;font-size:12.5px}
.dtable th,.dtable td{padding:8px 10px 8px 0;text-align:left;border-bottom:1px solid var(--rule);white-space:nowrap}
.dtable tbody tr:last-child th,.dtable tbody tr:last-child td{border-bottom:0}
.dtable thead th{font:500 10.5px/1 "Sofia Sans",monospace;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.dtable tbody th{font-weight:600;color:var(--ink)}
.dtable td{font-family:"Sofia Sans",monospace;color:var(--ink-dim);font-variant-numeric:tabular-nums}
.dtable .tb-note{font-family:"Sofia Sans",sans-serif;color:var(--muted)}
.dlog tbody th{white-space:normal;min-width:220px}
.dlog tbody th span{display:block;font-weight:400;font-size:11.5px;color:var(--muted)}
.lg-res{text-transform:capitalize}
.tb-more{font-size:12px;color:var(--muted);margin:8px 0}
/* scoped: these styles load on every page */
:is(.desk-head,.desk-stats,.proof,.dcard,.dtable,.passed,.ticket,.funnel,.trail,.checks,.rules) .good{color:var(--good)!important} :is(.desk-head,.desk-stats,.proof,.dcard,.dtable,.passed,.ticket,.funnel,.trail,.checks,.rules) .bad{color:var(--bad)!important} :is(.desk-head,.desk-stats,.proof,.dcard,.dtable,.passed,.ticket,.funnel,.trail,.checks,.rules) .dim{color:var(--muted)}

/* ---- equity ---- */
.equity{width:100%;height:auto;display:block}
.eq-grid{stroke:var(--rule);stroke-width:1} .eq-zero{stroke:var(--rule-strong)}
.eq-tick{font:500 10.5px "Sofia Sans",monospace;fill:var(--muted)}
.eq-band{fill:color-mix(in oklab,var(--muted) 16%,transparent)}
.eq-line{fill:none;stroke:var(--accent);stroke-width:2.2;stroke-linejoin:round;stroke-linecap:round}
.eq-dot{fill:var(--accent);stroke:var(--card);stroke-width:2}
.eq-key{margin:8px 0 0;font-size:11.5px;color:var(--muted);display:flex;align-items:center;gap:8px}
.eq-key i{display:inline-block;width:18px;height:3px;border-radius:2px}
.k-line{background:var(--accent)} .k-band{height:10px!important;background:color-mix(in oklab,var(--muted) 22%,transparent);margin-left:14px}

.desk-note{font-size:12px;line-height:1.55;color:var(--muted);max-width:92ch;margin:14px 0 0}
.desk-empty{color:var(--muted);font-size:13px;margin:8px 0}
.desk-empty-card{border:1px dashed var(--rule-strong);border-radius:14px;padding:26px 24px;margin-top:6px}
.desk-empty-card .dh3{margin:0 0 8px;padding:0;font:600 18px/1.2 "Sofia Sans",sans-serif;color:var(--ink)}
.desk-empty-card p{margin:0;font-size:13.5px;line-height:1.6;color:var(--ink-dim);max-width:70ch}

@media (max-width: 760px){
  .desk-head .dh1{font-size:30px} .desk-head .dh1 .dh-date{display:block;margin:8px 0 0}
  .pf-nums{grid-template-columns:repeat(2,minmax(0,1fr))}
  .tk-body{grid-template-columns:minmax(0,1fr) auto;gap:14px}
  .tk-stake{grid-column:1 / -1;text-align:left;display:flex;align-items:center;gap:12px}
  .tk-dollars,.pips{margin-top:0}
  .trail{grid-auto-flow:row;grid-auto-columns:auto;gap:8px}
  .tr-step{display:grid;grid-template-columns:22px auto;column-gap:10px;text-align:left;padding:0}
  .tr-step::before{display:none}
  .tr-node{grid-row:1 / span 2}
  .tr-label{margin-top:2px}
  .ck{grid-template-columns:1fr auto} .ck-text{grid-column:1 / -1}
  .funnel li{grid-template-columns:110px minmax(0,1fr) 32px 32px}
  .passed li{grid-template-columns:minmax(0,1fr) auto auto} .ps-why{grid-column:1 / -1}
}
@media (prefers-reduced-motion: no-preference){
  .fn-bar i{transition:width .35s ease}
}
"""
