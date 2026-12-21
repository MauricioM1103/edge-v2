"""Styles for the Factory page (ui/factory.py). Uses the app's own tokens from ui/tote.py."""

CSS = """<style>
.fx-head{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:10px 24px;margin:4px 0 14px}
.fx-h1{font-family:var(--f-display);font-weight:800;font-size:38px;line-height:1;text-transform:uppercase;color:var(--ink)}
.fx-sub{color:var(--muted);font-size:14px;margin:6px 0 0;max-width:68ch}
.fx-mode{display:inline-block;border:1px solid var(--accent);color:var(--accent);border-radius:4px;padding:3px 8px;font-size:12.5px;font-weight:700;margin-left:10px;vertical-align:middle;font-family:var(--f-body);text-transform:none;letter-spacing:0}
.fx-stats{display:flex;flex-wrap:wrap;gap:6px 22px;margin:0}
.fx-stats div{display:flex;flex-direction:column-reverse}
.fx-stats dt{font-size:12.5px;color:var(--muted)}
.fx-stats dd{margin:0;font-family:var(--f-display);font-weight:800;font-size:28px;line-height:1;color:var(--accent)}
.fx-line{list-style:none;margin:0 0 14px;padding:0;display:grid;grid-template-columns:repeat(6,minmax(0,1fr))}
.fx-line li,.fx-crew li{margin:0;font-size:12.5px;line-height:1.3}
.fx-st,.fx-st.halt,.fx-st.idle{position:relative;padding:0 5px;text-align:center;min-width:0}
.fx-st-h{background:var(--card);border:1px solid var(--rule-strong);border-bottom:0;border-radius:5px 5px 0 0;padding:8px 8px 6px;min-height:104px}
.fx-st-n{font-family:var(--f-display);font-weight:800;font-size:14px;color:var(--muted)}
.fx-st-nm{font-family:var(--f-display);font-weight:800;font-size:18px;line-height:1.05;text-transform:uppercase;color:var(--ink)}
.fx-st-c{font-family:var(--f-display);font-weight:800;font-size:34px;line-height:1;color:var(--accent)}
.fx-st-u{font-size:12px;color:var(--muted)}
.fx-belt{height:44px;margin:0 -5px;background:repeating-linear-gradient(90deg,#0b1626 0 14px,#13233a 14px 28px);border-top:3px solid var(--rule-strong);border-bottom:3px solid var(--rule-strong);display:flex;align-items:center;justify-content:center;gap:3px;overflow:hidden}
.fx-belt i{width:10px;height:24px;background:var(--paper);border-radius:1px;flex:none}
.fx-belt i.more{width:auto;height:auto;background:none;color:var(--ink-dim);font-style:normal;font-size:12px;padding-left:3px}
.fx-st::after{content:"";position:absolute;right:-3px;top:104px;width:6px;height:50px;background:var(--accent);border-radius:2px;z-index:1}
.fx-st:last-child::after{display:none}
.fx-bin{margin:8px 0 0;background:var(--well);border:1px dashed var(--rule-strong);border-radius:0 0 5px 5px;padding:8px;font-size:12.5px;line-height:1.35;color:var(--ink-dim);min-height:112px}
.fx-bin b{display:block;font-family:var(--f-display);font-weight:800;font-size:18px;color:var(--bad)}
.fx-bin b.zero{color:var(--muted)}
.fx-crew{list-style:none;margin:8px 0 0;padding:0;text-align:left;font-size:12.5px;color:var(--muted)}
.fx-crew li{display:flex;gap:6px;align-items:baseline;padding:3px 0;overflow-wrap:anywhere}
.fx-crew .d{flex:none;width:9px;height:9px;border-radius:50%;background:var(--good);align-self:center}
.fx-crew .failed .d{background:var(--bad);border-radius:0}
.fx-crew .off .d,.fx-crew .idle .d{background:none;border:1px solid var(--muted)}
.fx-crew .failed{color:var(--bad)}
.fx-st.halt .fx-st-h{border-color:var(--bad)} .fx-st.halt .fx-st-c{color:var(--bad);font-size:24px}
.fx-st.idle .fx-st-c{color:var(--muted);font-size:15px;font-family:var(--f-body);font-weight:600;line-height:2.2}
.fx-cmp{display:flex;flex-wrap:wrap;gap:6px 16px;align-items:baseline;background:var(--surface);border:1px solid var(--good);border-radius:4px;padding:10px 14px;margin:0 0 16px;font-size:14px;color:var(--ink-dim)}
.fx-cmp.diff{border-color:var(--accent)} .fx-cmp.err{border-color:var(--bad)}
.fx-cmp strong{font-family:var(--f-display);font-weight:800;font-size:20px;text-transform:uppercase;color:var(--ink)}
.fx-cmp ul{margin:4px 0 0;padding-left:18px;flex-basis:100%}
.fx-h2{font-family:var(--f-display);font-weight:800;font-size:24px;text-transform:uppercase;color:var(--ink);margin:20px 0 8px}
.fx-h2 small{font-family:var(--f-body);font-weight:500;font-size:13px;text-transform:none;color:var(--muted);margin-left:8px}
.fx-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;align-items:start}
.fx-tk{background:var(--paper);color:var(--paper-ink);border-radius:4px;overflow:hidden;min-width:0}
.fx-row{background:var(--card);color:var(--ink);border:1px solid var(--rule);border-radius:4px;overflow:hidden;min-width:0}
.fx-top{display:flex;justify-content:space-between;align-items:flex-end;gap:12px;padding:12px 14px 10px}
.fx-pick{font-family:var(--f-display);font-weight:800;font-size:26px;line-height:1.05;text-transform:uppercase;overflow-wrap:anywhere}
.fx-tk .fx-pick{color:var(--paper-ink)}
.fx-row .fx-pick{font-size:20px;color:var(--ink-dim)}
.fx-meta{font-size:12.5px;color:var(--paper-muted)} .fx-row .fx-meta{color:var(--muted)}
.fx-px{font-family:var(--f-display);font-weight:800;font-size:38px;line-height:.9;text-align:right;flex:none}
.fx-tk .fx-px{color:var(--paper-ink)}
.fx-px small{display:block;font-family:var(--f-body);font-weight:700;font-size:12.5px;margin-top:5px}
.fx-row .fx-px{font-size:26px;color:var(--ink-dim)}
.fx-punch{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));border-top:2px dashed var(--paper-perf);background:#ebe5d6}
.fx-row .fx-punch{border-top:1px dashed var(--rule-strong);background:var(--well)}
.fx-punch div{padding:8px 4px;text-align:center;border-right:1px solid var(--paper-rule);min-width:0}
.fx-row .fx-punch div{border-right-color:var(--rule)}
.fx-punch div:last-child{border-right:0}
.fx-punch b{display:block;font-size:12px;line-height:1.2;font-weight:700;color:var(--paper-dim);overflow-wrap:anywhere;min-height:1.2em}
.fx-row .fx-punch b{color:var(--muted)}
.fx-hole{display:block;width:16px;height:16px;border-radius:50%;margin:0 auto 4px;box-sizing:border-box}
.fx-hole.ok{background:var(--bg)} .fx-row .fx-hole.ok{background:var(--good)}
.fx-hole.warn{background:#C98A1B;border-radius:3px}
.fx-hole.stop{border:2px solid var(--paper-bad);background:linear-gradient(135deg,transparent 42%,var(--paper-bad) 42% 58%,transparent 58%)}
.fx-row .fx-hole.stop{border-color:var(--bad);background:linear-gradient(135deg,transparent 42%,var(--bad) 42% 58%,transparent 58%)}
.fx-hole.none{border:2px dotted #a39c8a} .fx-row .fx-hole.none{border-color:var(--rule-strong)}
.fx-punch .stop b{color:var(--paper-bad)} .fx-row .fx-punch .stop b{color:var(--bad)}
.fx-tk details{border-top:1px solid var(--paper-rule)} .fx-row details{border-top:1px solid var(--rule)}
.fx-tk summary,.fx-row summary,.fx-more>summary{min-height:44px;display:flex;align-items:center;padding:0 14px;font-size:13px;font-weight:600;cursor:pointer}
.fx-tk summary{color:var(--paper-dim)} .fx-row summary{color:var(--muted)}
.fx-tk summary:focus-visible,.fx-row summary:focus-visible,.fx-more>summary:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}
.fx-tk summary:focus-visible{outline-color:var(--paper-ink)}
.fx-said{margin:0;padding:0 14px 12px;font-size:13px}
.fx-said div{display:grid;grid-template-columns:minmax(0,11em) minmax(0,1fr);gap:10px;padding:5px 0;border-top:1px solid var(--paper-rule)}
.fx-row .fx-said div{border-top-color:var(--rule)}
.fx-said dt,.fx-said dd{font-size:13px;line-height:1.4}
.fx-said dt{color:var(--paper-muted)} .fx-row .fx-said dt{color:var(--muted)}
.fx-said dd{margin:0;font-weight:600;overflow-wrap:anywhere}
.fx-tk .fx-said dd{color:var(--paper-ink)}
.fx-more{margin:12px 0 0;border:1px solid var(--rule);border-radius:4px;background:var(--surface)}
.fx-more>summary{color:var(--ink);font-size:14px}
.fx-more>div{padding:0 12px 12px}
.fx-tbl{width:100%;border-collapse:collapse;font-size:13px;color:var(--ink-dim)}
.fx-tbl th,.fx-tbl td{text-align:left;padding:7px 8px;border-top:1px solid var(--rule);vertical-align:top}
.fx-tbl th{color:var(--muted);font-weight:600;font-size:12.5px} .fx-tbl td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.fx-tbl b{color:var(--ink)}
.fx-tbl .ph td{background:var(--bg);color:var(--accent);font-family:var(--f-display);font-weight:800;font-size:15px;text-transform:uppercase}
.fx-tbl .failed td,.fx-tbl .failed b{color:var(--bad)}
.fx-scroll{overflow-x:auto}
.fx-clv{display:flex;flex-wrap:wrap;gap:6px 22px;align-items:baseline;background:var(--surface);border:1px solid var(--rule);border-radius:4px;padding:10px 14px;font-size:14px;color:var(--ink-dim)}
.fx-clv b{font-family:var(--f-display);font-weight:800;font-size:26px;color:var(--accent)}
.fx-clv p{flex-basis:100%;margin:0;font-size:13px;color:var(--muted)}
.fx-none{color:var(--muted);font-size:14px;padding:8px 0;margin:0}
@media (max-width:820px){
 .fx-line{grid-template-columns:1fr}
 .fx-st,.fx-st.halt,.fx-st.idle{display:grid;grid-template-columns:104px minmax(0,1fr);gap:0 8px;padding:0 0 10px;text-align:left}
 .fx-st-h{border:1px solid var(--rule-strong);border-radius:5px;min-height:0}
 .fx-st::after{display:none}
 .fx-belt{margin:0;height:30px} .fx-belt i{height:16px}
 .fx-bin{margin:6px 0 0;min-height:0;border-radius:4px} .fx-crew{grid-column:1 / -1}
 .fx-grid{grid-template-columns:1fr} .fx-h1{font-size:30px}
 .fx-px{font-size:32px} .fx-pick{font-size:22px}
}
</style>"""
