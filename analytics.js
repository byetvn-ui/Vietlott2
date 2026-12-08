/* AI Prediction Lab: chỉ đọc JSON do GitHub Actions sinh, không tính toán nặng trên thiết bị. */
(() => {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, c => ({
    "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
  }[c]));
  const gameNow = () => document.querySelector('#gp button[aria-pressed="true"]')?.dataset.g || "655";
  const fmtDraw = (s) => {
    if (!s) return "—";
    const m = String(s).match(/^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}))?$/);
    return m ? `${m[3]}/${m[2]}/${m[1]}${m[4] ? " · "+m[4]+"h" : ""}` : esc(s);
  };
  const pct = (x) => x == null ? "—" : (100*x).toFixed(1)+"%";
  const balls = (nums, bonus) => (nums || []).map(n => `<span class="ball sm">${esc(n)}</span>`).join(" ") +
    (bonus == null ? "" : ` <b>+</b> <span class="ball sm gold">${esc(bonus)}</span>`);
  async function get(path) {
    const r = await fetch(path + "?v=" + Date.now(), {cache:"no-store"});
    if (!r.ok) throw new Error(path + " chưa được tạo");
    return r.json();
  }
  async function getLog() {
    const r = await fetch("predictions_log.jsonl?v=" + Date.now(), {cache:"no-store"});
    if (!r.ok) return [];
    const t = await r.text();
    return t.split(/\r?\n/).filter(Boolean).map(line => { try { return JSON.parse(line); } catch (_) { return null; } }).filter(Boolean);
  }
  function renderPrediction(events, game) {
    const preds = events.filter(e => e.event_type === "prediction" && e.game === game);
    const latest = preds[preds.length-1];
    const evals = new Map(events.filter(e => e.event_type === "evaluation").map(e => [e.prediction_id,e]));
    if (!latest) return `<p class="hint">Chưa có bản dự đoán đã khóa cho game này. Bot sẽ tự khóa bộ số trước kỳ quay kế tiếp khi workflow chạy.</p>`;
    const result = evals.get(latest.prediction_id);
    const rows = (latest.tickets || []).map((t,i) => {
      const scored = result?.tickets?.find(x => x.strategy === t.strategy);
      return `<div class="ticket">
        <div class="tl"><b>Bộ ${i+1} · ${esc(t.label)}</b><span class="badge">${esc(t.strategy)}</span></div>
        <div class="balls">${balls(t.numbers,t.bonus)}</div>
        ${scored ? `<div class="hint">Kết quả đối chiếu: <b>${scored.main_hits}/${t.numbers.length}</b> số chính${scored.bonus_hit ? " · trúng số phụ/đặc biệt" : ""}</div>` : ""}
      </div>`;
    }).join("");
    const overlap = latest.diversity?.pairwise_overlap || [];
    const maxOverlap = Math.max(0,...overlap.flatMap((row,i)=>row.filter((_,j)=>i!==j)));
    return `<div class="res">
      <b>🔒 Dự đoán đã khóa · ${esc(game)}</b>
      <div class="hint">Kỳ mục tiêu: <b>${fmtDraw(latest.target_draw)}</b> · tạo lúc ${esc(latest.created_at || "—")}</div>
      <div class="hint">Nguồn dữ liệu đến kỳ: ${fmtDraw(latest.source_latest_draw)} · seed: <code>${esc(latest.seed)}</code></div>
      ${rows}
      <div class="hint">Độ phủ: ${esc(latest.diversity?.unique_main_numbers_covered ?? "—")} số khác nhau · giao lớn nhất giữa hai vé: ${maxOverlap} số.</div>
      ${result ? `<div class="badge new">Đã tự động đối chiếu kết quả</div>` : `<div class="badge wait">Đang chờ kết quả kỳ mục tiêu</div>`}
    </div>`;
  }
  const HISTORY_LIMIT_PER_GAME = 40;
  const HISTORY_HIDDEN_KEY = "vietlott2_prediction_history_hidden_v1";
  function historyId(p) {
    return String(p.prediction_id || [p.game,p.target_draw,p.created_at,p.algorithm_version].join("|"));
  }
  function readHiddenHistory() {
    try {
      const value = JSON.parse(localStorage.getItem(HISTORY_HIDDEN_KEY) || "[]");
      return new Set(Array.isArray(value) ? value.map(String) : []);
    } catch (_) { return new Set(); }
  }
  function renderHistory(events, game) {
    const allPreds = events.filter(e => e.event_type === "prediction" && e.game === game);
    const retained = allPreds.slice(-HISTORY_LIMIT_PER_GAME);
    const hidden = readHiddenHistory();
    const preds = retained.filter(p => !hidden.has(historyId(p))).reverse();
    const evals = new Map(events.filter(e => e.event_type === "evaluation").map(e => [e.prediction_id,e]));
    if (!preds.length) return '<p class="hint">Không còn lịch sử đang hiển thị trong 40 kỳ gần nhất của trò chơi này.</p>';
    const controls = '<div class="tl history-tools"><label><input type="checkbox" id="predictionHistorySelectAll"> Chọn tất cả</label><button class="btn" id="predictionHistoryDelete" type="button">🗑️ Xóa mục đã chọn</button></div><p class="hint">Hiển thị tối đa ' + Math.min(retained.length,HISTORY_LIMIT_PER_GAME) + '/40 kỳ gần nhất. Với 5/35 (2 kỳ/ngày), 40 kỳ tương đương khoảng 20 ngày.</p>';
    const rows = preds.map((p) => {
      const id = historyId(p);
      const ev = evals.get(p.prediction_id);
      const ticketCount = (p.tickets || []).length;
      const hits = ev ? (ev.tickets || []).reduce((n,t)=>n+(t.main_hits||0),0) : null;
      const hitSet = new Set(ev?.result_numbers || []);
      const tk = (p.tickets || []).map((t,j) => {
        const sc = ev?.tickets?.find(x => x.strategy === t.strategy);
        const nums = (t.numbers || []).map(n => '<span class="ball sm' + (hitSet.has(n) ? '' : ' plain') + '">' + n + '</span>').join(' ');
        const bonus = t.bonus != null ? ' <span class="ball sm plain" title="Số phụ/đặc biệt">+' + t.bonus + '</span>' : '';
        return '<div class="pc"><b>Bộ ' + (j+1) + '</b> · ' + esc(t.label || t.strategy) + '<div class="balls">' + nums + bonus + '</div>' + (sc ? '<small>Trùng ' + sc.main_hits + '/' + (t.numbers||[]).length + (sc.bonus_hit ? ' · trúng số phụ' : '') + '</small>' : '') + '</div>';
      }).join('');
      const res = ev ? '<div class="pc">Kết quả quay: <div class="balls">' + (ev.result_numbers||[]).map(n=>'<span class="ball sm">' + n + '</span>').join('') + (ev.result_bonus != null ? ' <span class="ball sm plain">+' + ev.result_bonus + '</span>' : '') + '</div></div>' : '';
      return '<div class="nrow"><label class="history-select-row"><input class="prediction-history-check" type="checkbox" value="' + esc(id) + '"><b>' + fmtDraw(p.target_draw) + '</b></label> · ' + ticketCount + ' vé · <span class="badge ' + (ev ? 'new' : 'wait') + '">' + (ev ? 'Đã đối chiếu' : 'Đang chờ') + '</span>' + (ev ? '<div class="pc">Tổng số chính trùng trên danh mục: ' + hits + '</div>' : '') + res + tk + '<div class="pc">Tạo lúc ' + esc(p.created_at || '—') + ' · phiên bản ' + esc(p.algorithm_version || '—') + '</div></div>';
    }).join('');
    return controls + rows;
  }
  function deleteSelectedPredictionHistory() {
    const checks = Array.from(document.querySelectorAll("#labHistory .prediction-history-check:checked"));
    if (!checks.length) return;
    if (!window.confirm("Ẩn " + checks.length + " kỳ đã chọn khỏi lịch sử trên thiết bị này? Dữ liệu nguồn trên GitHub không bị xóa.")) return;
    const hidden = readHiddenHistory();
    checks.forEach(input => hidden.add(input.value));
    try {
      localStorage.setItem(HISTORY_HIDDEN_KEY, JSON.stringify(Array.from(hidden)));
      refresh();
    } catch (_) {
      const node = $("#labHistory");
      if (node) node.insertAdjacentHTML("afterbegin", '<p class="hint">Không thể lưu lựa chọn xóa trong bộ nhớ trình duyệt.</p>');
    }
  }
  function renderAnalytics(data, game) {
    const g = data?.games?.[game];
    if (!g) return `<p>Chưa có thống kê cho game ${esc(game)}.</p>`;
    const hot = g.windows?.["60"]?.frequency || [];
    const gap = g.gap || [];
    const pairs = g.pairs || [];
    const triples = g.triples || [];
    return `<div class="hint">Số kỳ dữ liệu: <b>${esc(g.draw_count)}</b> · mới nhất: <b>${fmtDraw(g.latest_draw)}</b></div>
      <div class="hl most"><b>🔥 Tần suất 60 kỳ gần nhất</b><div class="balls">${hot.slice(0,8).map(x=>`<span class="ball sm">${x.number}</span><small>${x.count}</small>`).join(" ")}</div></div>
      <div class="hl gap"><b>⏳ Vắng mặt lâu nhất</b><div class="balls">${gap.slice(0,8).map(x=>`<span class="ball sm plain">${x.number}</span><small>${x.draws_absent} kỳ</small>`).join(" ")}</div></div>
      <p class="hint">Chu kỳ xuất hiện mô tả: ${(g.cycles||[]).slice(0,6).map(x=>`<b>${x.number}</b> · TB ${x.mean_interval} kỳ · hiện vắng ${x.current_gap}`).join(" / ") || "—"}</p>
      <p class="hint">Cặp thường xuất hiện cùng nhau: ${pairs.slice(0,5).map(x=>`<b>${x.numbers.join("-")}</b> (${x.count})`).join(" · ") || "—"}</p>
      <p class="hint">Bộ ba nổi bật: ${triples.slice(0,4).map(x=>`<b>${x.numbers.join("-")}</b> (${x.count})`).join(" · ") || "—"}</p>
      <p class="hint">Phân phối tổng: ${esc(g.distribution?.sum?.min)}–${esc(g.distribution?.sum?.max)}, trung bình ${esc(g.distribution?.sum?.mean)}. Mức lệch tần suất 60 kỳ: <b>${esc(g.anomaly?.level || "—")}</b> (max |z|=${esc(g.anomaly?.max_abs_z ?? "—")}).</p>
      <p class="hint">Mốc cặp/bộ ba theo mô hình rút đều: kỳ vọng mỗi cặp ${esc(g.cooccurrence_baseline?.pair_expected_per_specific_set ?? "—")}, mỗi bộ ba ${esc(g.cooccurrence_baseline?.triple_expected_per_specific_set ?? "—")}. Z chỉ để sàng lọc mô tả, chưa hiệu chỉnh đa kiểm định.</p>
      ${g.bonus ? `<p class="hint">Số phụ/đặc biệt: phạm vi ${g.bonus.range.join("–")}. ${game==="535" ? `Tách riêng 13h (${esc(g.by_hour?.["13"]?.draw_count ?? 0)} kỳ) và 21h (${esc(g.by_hour?.["21"]?.draw_count ?? 0)} kỳ).` : "Được thống kê riêng với số chính."}</p>` : ""}
      <p class="hint">Cập nhật: ${esc(data.generated_at || "—")}. ${esc(g.methodology || "")}</p>`;
  }
  function renderEvaluation(data, game) {
    const g = data?.games?.[game];
    if (!g) return `<p>Chưa có kết quả kiểm định cho game này.</p>`;
    const entries = Object.entries(g.methods || {}).sort((a,b)=>(b[1].ge2_rate||0)-(a[1].ge2_rate||0));
    const body = entries.map(([key,m]) => `<tr>
      <td><b>${esc(m.label)}</b></td><td>${pct(m.ge2_rate)}</td>
      <td>${m.ge2_ci95 ? pct(m.ge2_ci95[0])+"–"+pct(m.ge2_ci95[1]) : "—"}</td>
      <td>${pct(m.ge2_rate_diff_vs_random)} (${m.paired_diff_ci95 ? pct(m.paired_diff_ci95[0])+"–"+pct(m.paired_diff_ci95[1]) : "—"})</td>
      <td>${esc(m.bh_q_value)}</td><td>${m.significant_after_bh_0_05 ? "Có" : "Không"}</td>
    </tr>`).join("");
    const random = g.random_control || {};
    const prod = g.production_portfolio || {};
    const portfolioRandom = g.five_ticket_random_control || {};
    const portfolioComparison = g.portfolio_comparison || {};
    const segments = (g.segments || []).slice(0,5).map(s=>`#${s.target_offset[0]}–${s.target_offset[1]}: ${pct(s.rnd?.ge2_rate)}`).join(" · ");
    return `<div class="hint">Walk-forward: <b>${esc(g.draws_evaluated)}</b> kỳ · tối thiểu ${esc(g.minimum_training_draws)} kỳ huấn luyện · ${esc(g.random_simulations_per_target)} mô phỏng ngẫu nhiên/kỳ.</div>
      <div class="note">Đối chứng ngẫu nhiên 1 vé: TB ${esc(random.mean_hits_per_ticket)} số chính/vé · tỷ lệ ≥2 số ${pct(random.ge2_rate)} · CI95 ${random.ge2_ci95 ? pct(random.ge2_ci95[0])+"–"+pct(random.ge2_ci95[1]) : "—"}.</div>
      <div class="note">Danh mục 5 vé production: có ít nhất 1 vé đạt ≥2 số ở ${pct(prod.any_ticket_ge2_rate)} số kỳ · TB ${esc(prod.mean_hits_per_ticket)} số/vé. Random 5 vé cùng giới hạn overlap: ${pct(portfolioRandom.mean_any_ticket_ge2_rate)} số kỳ có ít nhất 1 vé ≥2 · TB ${esc(portfolioRandom.mean_hits_per_ticket)} số/vé (${esc(portfolioRandom.portfolio_simulation_count)} danh mục đối chứng). Chênh lệch production − random: ${pct(portfolioComparison.any_ticket_ge2_rate_diff_vs_random)}.</div>
      <p class="table-scroll-hint">↔ Vuốt ngang để xem đầy đủ các cột</p><div class="table-scroll table-scroll--wide" role="region" aria-label="Bảng kiểm định các phương pháp" tabindex="0"><table class="stk lb"><thead><tr><th>Phương pháp</th><th>≥2 số</th><th>CI95</th><th>Δ vs ngẫu nhiên</th><th>BH q</th><th>Ý nghĩa*</th></tr></thead><tbody>${body}</tbody></table></div>
      <p class="hint">Các đoạn 100 kỳ gần nhất (tính từ kỳ đích mới nhất): ${segments || "—"}</p>
      <p class="hint">* Ý nghĩa thống kê sau hiệu chỉnh Benjamini–Hochberg ở ngưỡng 0,05. q-value không chứng minh lợi thế dự báo.</p>
      <p class="hint">${esc(g.interpretation || "")}</p>`;
  }
  async function initAssistant() {
    const status = $("#assistantStatus"), send = $("#assistantSend"), input = $("#assistantQuestion"), answer = $("#assistantAnswer");
    if (!status || !send || !input || !answer || send.dataset.initialized === "1") return;
    send.dataset.initialized = "1";
    try {
      const r = await fetch("/api/assistant/status", {cache:"no-store"});
      if (!r.ok) throw new Error("not available");
      const state = await r.json();
      if (state.available) {
        status.textContent = "AI đã cấu hình ở backend. Chỉ phát sinh phí khi bấm gửi câu hỏi.";
        send.disabled = false;
      } else {
        status.textContent = "Chưa cấu hình API key ở backend. AI hội thoại đang tắt; Analytics/Evaluation vẫn miễn phí.";
      }
    } catch (_) {
      status.textContent = "AI hội thoại cần backend server.py có cấu hình API key; GitHub Pages tĩnh không gọi API trực tiếp.";
    }
    send.addEventListener("click", async () => {
      const message = input.value.trim();
      if (!message) { answer.textContent = "Nhập câu hỏi trước khi gửi."; return; }
      send.disabled = true; answer.textContent = "Đang chờ phản hồi AI…";
      try {
        const r = await fetch("/api/assistant", {method:"POST", headers:{"Content-Type":"application/json"},
          body:JSON.stringify({game:gameNow(), message})});
        const data = await r.json();
        if (!r.ok) throw new Error(data.error || "Không gọi được AI.");
        answer.textContent = data.answer || "AI không trả về nội dung.";
      } catch (e) { answer.textContent = e.message || "Không gọi được AI."; }
      finally { send.disabled = false; }
    });
  }

  async function refresh() {
    const status=$("#labStatus"), pred=$("#labPrediction"), ana=$("#labAnalytics"), eva=$("#labEvaluation"), hist=$("#labHistory");
    if (!status || !pred || !ana || !eva) return;
    const game=gameNow();
    try {
      const [events, analytics, evaluation] = await Promise.all([getLog(),get("analytics.json"),get("evaluation.json")]);
      status.textContent = `Đã tải dữ liệu Lab · game ${game} · ${new Date().toLocaleString("vi-VN")}`;
      const predictionHtml = renderPrediction(events,game);
      pred.innerHTML=predictionHtml;
      const official = $("#predOfficial"); if (official) official.innerHTML = predictionHtml;
      ana.innerHTML=renderAnalytics(analytics,game);
      eva.innerHTML=renderEvaluation(evaluation,game);
      if (hist) hist.innerHTML=renderHistory(events,game);
    } catch (e) {
      status.textContent="Dữ liệu Lab đang chờ GitHub Actions chạy lần đầu hoặc chưa tạo đủ tệp.";
      if (!pred.innerHTML) pred.innerHTML=`<p class="hint">${esc(e.message)}</p>`;
    }
  }
  window.VietlottLab={refresh};
  document.addEventListener("click",e=>{
    if (e.target.closest("#predictionHistoryDelete")) deleteSelectedPredictionHistory();
    if (e.target.closest("#predictionHistorySelectAll")) {
      const checked = e.target.checked;
      document.querySelectorAll("#labHistory .prediction-history-check").forEach(input => { input.checked = checked; });
    }
    if (e.target.closest("#gp button")) setTimeout(refresh,100);
    if (e.target.closest(".tab") || e.target.closest('[data-tab="pred"]')) setTimeout(refresh,150);
  });
  document.addEventListener("DOMContentLoaded",()=>{refresh();initAssistant();});
  setTimeout(()=>{refresh();initAssistant();},1200);
  setInterval(()=>{ if (!$("#t-lab")?.hidden || !$("#t-pred")?.hidden) refresh(); },60000);
})();