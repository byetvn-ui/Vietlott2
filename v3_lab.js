/* Vietlott2 3.0 Lab: versioned v3 outputs and local prediction result tracking. */
(() => {
  "use strict";
  const $ = (selector) => document.querySelector(selector);
  const esc = (value) => String(value ?? "").replace(/[&<>"']/g, ch => ({
    "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
  }[ch]));
  const gameNow = () => $('#gp button[aria-pressed="true"]')?.dataset.g || "655";
  const pct = (value) => value == null ? "—" : (100 * value).toFixed(2) + "%";
  const pp = (value) => value == null ? "—" :
    (value > 0 ? "+" : "") + (100 * value).toFixed(2) + " điểm %";
  const range = (values) => Array.isArray(values) && values.length === 2
    ? pct(values[0]) + " – " + pct(values[1]) : "—";
  async function readJson(path) {
    const response = await fetch(path + "?v=" + Date.now(), {cache:"no-store"});
    if (!response.ok) throw new Error(path + " chưa có trên nhánh này.");
    return response.json();
  }
  function renderNumberList(items, key, suffix) {
    return (items || []).slice(0, 10).map(item =>
      '<span class="ball sm">' + esc(item.number) + '</span><small>' +
      esc(item[key]) + (suffix || "") + '</small>'
    ).join(" ");
  }
  function renderAnalytics(payload, game) {
    const data = payload?.games?.[game];
    if (!data) return '<p class="hint">Chưa có thống kê v3 cho game ' + esc(game) + '.</p>';
    const hot = data.windows?.["60"]?.top || [];
    const gaps = data.largest_current_gaps || [];
    const cycles = (data.cycle_profile || []).slice(0, 8);
    const pairs = data.pairs || [];
    const triples = data.triples || [];
    const bonus = data.bonus?.profile || [];
    return [
      '<p class="hint">Nguồn: ' + esc(data.draw_count) + ' kỳ · mới nhất: <b>' + esc(data.latest_draw || "—") + '</b></p>',
      '<p><b>Tần suất 60 kỳ gần nhất</b></p><div class="balls">' + renderNumberList(hot, "count", " lần") + '</div>',
      '<p><b>Khoảng vắng hiện tại dài nhất</b></p><div class="balls">' + renderNumberList(gaps, "current_gap", " kỳ") + '</div>',
      '<p><b>Chu kỳ quan sát</b></p><p class="hint">' +
        (cycles.map(item => '<b>' + esc(item.number) + '</b>: TB ' +
          esc(item.cycle?.mean ?? "—") + ' kỳ; CV ' + esc(item.cycle?.cv ?? "—")).join(" · ") ||
          "Chưa đủ lần xuất hiện để ước lượng chu kỳ.") + '</p>',
      '<p><b>Cặp / bộ ba xuất hiện cùng nhau</b></p>',
      '<p class="hint">' + pairs.slice(0, 6).map(item =>
        item.numbers.map(esc).join("-") + " (" + esc(item.count) + ", q=" + esc(item.bh_q_value) + ")"
      ).join(" · ") + '</p>',
      '<p class="hint">' + triples.slice(0, 4).map(item =>
        item.numbers.map(esc).join("-") + " (" + esc(item.count) + ", q=" + esc(item.bh_q_value) + ")"
      ).join(" · ") + '</p>',
      bonus.length ? '<p class="hint">Số phụ/đặc biệt: ' + bonus.map(item =>
        esc(item.number) + " (" + esc(item.count) + " lần, vắng " + esc(item.current_gap) + " kỳ)"
      ).join(" · ") + '</p>' : "",
      game === "535" ? '<p class="hint">Lotto 5/35: 13h có ' +
        esc(data.draws_by_hour?.["13"] ?? 0) + ' kỳ; 21h có ' +
        esc(data.draws_by_hour?.["21"] ?? 0) + ' kỳ.</p>' : "",
      '<p class="hint">Tạo lúc ' + esc(payload.generated_at || "—") +
        '. Đây là thống kê mô tả, không phải tín hiệu dự báo.</p>'
    ].join("");
  }
  const LOCKED_KEY = "vietlott2_v3_locked_predictions_v1";
  const TIER_LABELS = {
    "655": {j1:"Jackpot 1 (6 số)",j2:"Jackpot 2 (5 số + số phụ)",m5:"Giải nhất (5 số)",m4:"Giải nhì (4 số)",m3:"Giải ba (3 số)"},
    "645": {j1:"Jackpot (6 số)",m5:"Giải nhất (5 số)",m4:"Giải nhì (4 số)",m3:"Giải ba (3 số)"},
    "535": {j1:"Độc đắc (5 số + ĐB)",g1:"Giải nhất (5 số)",g2:"Giải nhì (4 số + ĐB)",g3:"Giải ba (4 số)",g4:"Giải tư (3 số + ĐB)",g5:"Giải năm (3 số)",kk:"Khuyến khích (≤2 số + ĐB)"}
  };
  const MAX_LOCKED_PER_GAME = 40;
  function pruneLocked(items) {
    const groups = new Map();
    (Array.isArray(items) ? items : []).forEach(item => {
      if (!item || !item.game || !item.key) return;
      const list = groups.get(item.game) || [];
      list.push(item); groups.set(item.game, list);
    });
    return Array.from(groups.values()).flatMap(list =>
      list.sort((a,b) => String(b.target_draw || "").localeCompare(String(a.target_draw || "")))
        .slice(0, MAX_LOCKED_PER_GAME)
    ).sort((a,b) => String(a.target_draw || "").localeCompare(String(b.target_draw || "")));
  }
  function readLocked() {
    try {
      const raw = JSON.parse(localStorage.getItem(LOCKED_KEY) || "[]");
      const value = Array.isArray(raw) ? raw : [];
      const trimmed = pruneLocked(value);
      if (trimmed.length !== value.length) localStorage.setItem(LOCKED_KEY, JSON.stringify(trimmed));
      return trimmed;
    } catch (_) { return []; }
  }
  function writeLocked(items) {
    try { localStorage.setItem(LOCKED_KEY, JSON.stringify(pruneLocked(items))); return true; }
    catch (_) { return false; }
  }
  function deleteSelectedLocked() {
    const game = gameNow();
    const selected = Array.from(document.querySelectorAll("#labV3Tracker .lab-history-select:checked"))
      .map(input => input.value);
    if (!selected.length) return;
    if (!window.confirm("Xóa " + selected.length + " lịch sử đã chọn? Thao tác này không thể hoàn tác.")) return;
    const remove = new Set(selected);
    const remaining = readLocked().filter(item => item.game !== game || !remove.has(item.key));
    if (!writeLocked(remaining)) {
      const status = $("#labV3Status");
      if (status) status.textContent = "Không thể cập nhật lịch sử trong bộ nhớ trình duyệt.";
      return;
    }
    refresh();
  }
  function targetKey(game, target) { return game + "|" + target; }
  function targetTime(data) {
    if (data.target_time) return Date.parse(data.target_time);
    const match = String(data.target_draw || "").match(/^(\d{4}-\d{2}-\d{2})(?:T(\d{2}))?$/);
    return match ? Date.parse(match[1] + "T" + (match[2] || "18") + ":00:00+07:00") : NaN;
  }
  function drawLabel(value) {
    const match = String(value || "").match(/^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}))?$/);
    return match ? match[3] + "/" + match[2] + "/" + match[1] +
      (match[4] ? " · " + match[4] + "h" : "") : esc(value || "—");
  }
  function findDraw(game, target) {
    const rows = window.LOTTO_DATA?.games?.[game]?.rows || [];
    return rows.find(row => {
      const key = game === "535" ? row.d + "T" + String(row.h).padStart(2, "0") : row.d;
      return key === target;
    }) || null;
  }
  function evaluateTicket(game, ticket, draw) {
    const main = Array.isArray(ticket.numbers) ? ticket.numbers : [];
    const hits = draw.n.filter(number => main.includes(number));
    const specialHit = game === "535"
      ? ticket.bonus != null && ticket.bonus === draw.b
      : game === "655" && draw.b != null && main.includes(draw.b);
    let tier = null;
    if (game === "535") {
      tier = hits.length === 5 ? (specialHit ? "j1" : "g1")
        : hits.length === 4 ? (specialHit ? "g2" : "g3")
        : hits.length === 3 ? (specialHit ? "g4" : "g5")
        : specialHit ? "kk" : null;
    } else if (game === "655") {
      tier = hits.length === 6 ? "j1"
        : hits.length === 5 && specialHit ? "j2"
        : hits.length >= 3 ? "m" + hits.length : null;
    } else {
      tier = hits.length === 6 ? "j1" : hits.length >= 3 ? "m" + hits.length : null;
    }
    return {hits, specialHit, tier, label: tier ? TIER_LABELS[game][tier] : "Không trúng giải"};
  }
  function renderPrediction(payload, game) {
    const data = payload?.games?.[game];
    if (!data) return '<p class="hint">Chưa có bản xem trước v3 cho game ' + esc(game) + '.</p>';
    const tickets = (data.tickets || []).map((ticket, index) => {
      const balls = (ticket.numbers || []).map(number =>
        '<span class="ball sm">' + esc(number) + '</span>'
      ).join(" ");
      const heading = "Bộ " + (index + 1) + " · " + esc(ticket.label || "Chiến lược");
      const special = game === "535" && ticket.bonus != null
        ? ' <b>+</b> <span class="ball sm gold">' + esc(ticket.bonus) + '</span>' : "";
      return '<div class="ticket v3-ticket"><div class="tl"><b>' + heading +
        '</b><span class="badge">' + esc(ticket.strategy || "") + '</span></div><div class="balls">' +
        balls + special + '</div></div>';
    }).join("");
    return '<p class="hint">Kỳ mục tiêu: <b>' + drawLabel(data.target_draw) +
      '</b> · dữ liệu nguồn đến: ' + drawLabel(data.source_latest_draw) +
      ' · tập ứng viên ' + esc(data.parameters?.candidate_pool_per_strategy ?? "—") +
      ' ứng viên/chiến lược.</p>' +
      '<section id="labV3CurrentPreview"><b>Bộ máy dự đoán v3 — 5 dãy</b>' +
      tickets + '</section>' +
      '<p class="hint">' + esc(data.disclaimer || "Bản xem trước phục vụ nghiên cứu; không phải vé đã khóa.") + '</p>';
  }
  function renderEvaluation(payload, game) {
    const data = payload?.games?.[game];
    if (!data) return '<p class="hint">Chưa có kiểm định v3 cho game ' + esc(game) + '.</p>';
    const production = data.production_portfolio || {};
    const random = data.coverage_matched_random_control || {};
    const paired = data.paired_comparison || {};
    const bonus = data.bonus_evaluation;
    const mainQ = paired.any_ticket_ge2_bh_q_value;
    return [
      '<p class="hint">Kiểm định cuốn chiếu ' + esc(data.draws_evaluated) +
        ' kỳ · tập ứng viên ' + esc(data.candidate_pool_per_strategy) + ' ứng viên/chiến lược.</p>',
      '<div class="note"><b>Danh mục v3 — 5 vé</b><br>',
      'Có ít nhất một vé đạt ≥2 số chính: <b>' + pct(production.any_ticket_ge2_rate) + '</b><br>',
      'Đối chứng ngẫu nhiên ghép chính xác độ phủ số: <b>' + pct(random.any_ticket_ge2_rate) + '</b><br>',
      'Chênh lệch v3 − đối chứng ngẫu nhiên: <b>' + pp(paired.any_ticket_ge2_rate_diff) + '</b><br>',
      'CI95 xấp xỉ: ' + range(paired.any_ticket_ge2_rate_diff_ci95_normal) +
        ' · p=' + esc(paired.any_ticket_ge2_one_sided_p_approx) + ' · BH q=' + esc(mainQ ?? "—") + '</div>',
      bonus ? '<div class="note"><b>Số phụ / số đặc biệt</b><br>V3: ' +
        pct(bonus.production_any_ticket_bonus_hit_rate) + ' · đối chứng ngẫu nhiên cùng điều kiện: ' +
        pct(bonus.matched_random_any_ticket_bonus_hit_rate) + '<br>Chênh lệch: ' +
        pp(bonus.any_ticket_bonus_hit_rate_diff) + ' · BH q=' +
        esc(bonus.any_ticket_bonus_hit_bh_q_value ?? "—") + '</div>' : "",
      '<p class="hint">Đối chứng ngẫu nhiên giữ 5 vé, giới hạn mức trùng lặp và số lượng số chính duy nhất được phủ giống hệt danh mục v3. Đối chứng được lấy mẫu dưới các ràng buộc này, không khẳng định phân phối đều trên mọi danh mục khả thi.</p>',
      '<p class="hint">Các p-value/khoảng tin cậy dùng xấp xỉ chuẩn; kết quả lịch sử không chứng minh lợi thế ở kỳ quay tương lai. ' +
        esc(payload.multiple_testing?.interpretation || "") + '</p>'
    ].join("");
  }
  function renderTracker(preview, game) {
    const node = $("#labV3Tracker");
    if (!node) return;
    const data = preview?.games?.[game];
    if (!data) { node.innerHTML = '<p class="hint">Chưa có bộ dự đoán để theo dõi.</p>'; return; }
    const locked = readLocked();
    const key = targetKey(game, data.target_draw);
    const existing = locked.find(item => item.key === key);
    const now = Date.now(), deadline = targetTime(data);
    const canLock = !existing && Number.isFinite(deadline) && now < deadline && !findDraw(game, data.target_draw);
    const lockButton = existing
      ? '<span class="badge new">Đã khóa · không ghi đè</span>'
      : '<button class="btn gold" id="labV3Lock" type="button" ' + (canLock ? "" : "disabled") +
        '>🔒 Khóa 5 bộ cho kỳ này</button>';
    const lockMessage = existing
      ? 'Đã lưu trên thiết bị này lúc ' + esc(new Date(existing.locked_at).toLocaleString("vi-VN")) + '.'
      : canLock ? 'Khóa trước giờ quay để giữ nguyên 5 bộ, kể cả khi bản xem trước được cập nhật.'
      : 'Đã qua giờ mục tiêu hoặc kỳ đã có kết quả; không cho khóa muộn để tránh sai lệch hồi cứu.';
    const records = locked.filter(item => item.game === game).sort((a,b) =>
      String(b.target_draw).localeCompare(String(a.target_draw)));
    const evaluated = records.map(item => {
      const draw = findDraw(game, item.target_draw);
      return draw ? {item, draw, tickets:item.tickets.map(ticket => evaluateTicket(game,ticket,draw))} : {item, draw:null};
    });
    const complete = evaluated.filter(item => item.draw);
    const strategyStats = new Map();
    for (const record of complete) record.item.tickets.forEach((ticket,index) => {
      const result = evaluateTicket(game,ticket,record.draw);
      const stat = strategyStats.get(ticket.strategy) || {label:ticket.label, draws:0, hits:0, prizes:0};
      stat.draws += 1; stat.hits += result.hits.length; stat.prizes += result.tier ? 1 : 0;
      strategyStats.set(ticket.strategy,stat);
    });
    const stats = strategyStats.size ? '<h4>Hiệu suất tích lũy theo chiến lược</h4><div class="table-scroll"><table><thead><tr><th>Chiến lược</th><th>Kỳ</th><th>TB số chính trúng/kỳ</th><th>Số vé có giải</th></tr></thead><tbody>' +
      Array.from(strategyStats.values()).map(stat => '<tr><td>' + esc(stat.label) + '</td><td>' + stat.draws +
        '</td><td>' + (stat.hits / stat.draws).toFixed(2) + '</td><td>' + stat.prizes +
        '</td></tr>').join("") + '</tbody></table></div>' : '<p class="hint">Chưa có kỳ nào được đối chiếu. Kết quả sẽ xuất hiện khi dữ liệu quay thực tế có kỳ đã khóa.</p>';
    const history = evaluated.length ? evaluated.map(record => {
      const title = '<label class="lab-history-row"><input class="lab-history-select" type="checkbox" value="' + esc(record.item.key) + '"><b>Kỳ ' + drawLabel(record.item.target_draw) + '</b></label>';
      const resultLine = record.draw
        ? '<p class="hint">Kết quả thực tế: ' + record.draw.n.map(n => '<span class="ball sm">' + esc(String(n).padStart(2, "0")) + '</span>').join(" ") +
          (record.draw.b != null ? ' <span class="plus">+</span> <span class="ball sm gold">' + esc(String(record.draw.b).padStart(2, "0")) + '</span>' : '') + '</p>'
        : '<p class="hint">Đang chờ kết quả · 5 bộ đã khóa được lưu bên dưới.</p>';
      const pad2 = n => String(n).padStart(2, "0");
      const drawSet = record.draw ? new Set(record.draw.n) : null;
      const max = game === "535" ? 5 : 6;
      const lines = record.item.tickets.map((ticket,index) => {
        const outcome = record.draw ? record.tickets[index] : null;
        const main = (ticket.numbers || []).slice().sort((x, y) => x - y);
        let balls = main.map(n => '<span class="ball sm' + (drawSet ? (drawSet.has(n) ? " hit" : " miss") : "") + '">' + esc(pad2(n)) + '</span>').join("");
        if (game === "535" && ticket.bonus != null) {
          balls += '<span class="plus">+</span><span class="ball sm gold' + (record.draw ? (ticket.bonus === record.draw.b ? " hit" : " miss") : "") + '">' + esc(pad2(ticket.bonus)) + '</span>';
        }
        const info = outcome
          ? '<div class="pc">Trúng ' + outcome.hits.length + '/' + max +
            (outcome.specialHit ? ' + ' + (game === "535" ? "ĐB" : "phụ") : '') +
            (outcome.tier ? ' · ' + esc(outcome.label) : ' · Không trúng giải') + '</div>'
          : '<div class="pc">Đang chờ kết quả</div>';
        return '<div style="margin:8px 0"><div class="hint"><b>Dãy ' + (index + 1) + '</b></div>' +
          '<div class="flex" style="gap:5px;flex-wrap:wrap">' + balls + '</div>' + info + '</div>';
      }).join("");
      return '<div class="note">' + title + resultLine +
        '<p><b>5 dãy dự đoán đã khóa</b></p>' + lines + '</div>';
    }).join("") : '<p class="hint">Chưa có dự đoán nào được khóa trên thiết bị này.</p>';
    const historyTools = evaluated.length
      ? '<div class="tl lab-history-tools" style="flex-wrap:wrap;gap:8px"><label style="white-space:nowrap"><input id="labV3SelectAll" type="checkbox"> Chọn tất cả</label><button class="btn" id="labV3DeleteSelected" type="button">🗑️ Xóa mục đã chọn</button></div><p class="hint">Đang lưu tối đa 40 kỳ cho mỗi trò chơi. Khi vượt giới hạn, lịch sử cũ nhất tự động bị xóa.</p>'
      : "";
    node.innerHTML = '<div class="note"><div class="tl"><b>Kỳ mục tiêu: ' + drawLabel(data.target_draw) +
      '</b>' + lockButton + '</div><p class="hint">' + lockMessage +
      '</p><p class="hint">Bản lưu khóa chỉ chứa đúng 5 bộ của Prediction Engine v3 cho game này.</p></div>' +
      stats + '<h4>Lịch sử đối chiếu</h4>' + historyTools + history +
      '<p class="hint">Lưu trữ bằng bộ nhớ cục bộ của trình duyệt trên thiết bị này (localStorage), không tự đồng bộ sang thiết bị khác. Xóa dữ liệu trang hoặc đổi trình duyệt có thể làm mất bản khóa.</p>';
  }
  function lockCurrentPrediction() {
    const status = $("#labV3Status");
    const button = $("#labV3Lock");
    if (!button || button.disabled) return;
    const game = gameNow();
    const preview = window.__vietlottV3Preview?.games?.[game];
    if (!preview) { status.textContent = "Chưa có bộ dự đoán để khóa."; return; }
    const key = targetKey(game, preview.target_draw);
    const items = readLocked();
    if (items.some(item => item.key === key)) { status.textContent = "Kỳ này đã được khóa trước đó; không ghi đè."; return; }
    if (!Number.isFinite(targetTime(preview)) || Date.now() >= targetTime(preview) || findDraw(game,preview.target_draw)) {
      status.textContent = "Không thể khóa sau giờ quay hoặc sau khi đã có kết quả.";
      return;
    }
    const item = {
      key, game, target_draw: preview.target_draw, target_time: preview.target_time,
      prediction_id: preview.prediction_id, algorithm_version: preview.algorithm_version,
      source_latest_draw: preview.source_latest_draw, locked_at: new Date().toISOString(),
      tickets: (preview.tickets || []).map(ticket => ({
        strategy: ticket.strategy, label: ticket.label,
        numbers: ticket.numbers.slice(), bonus: ticket.bonus ?? null
      }))
    };
    if (item.tickets.length !== 5 || !writeLocked(items.concat(item))) {
      status.textContent = "Không lưu được bản khóa. Kiểm tra quyền lưu trữ của trình duyệt.";
      return;
    }
    refresh();
  }
  async function refresh() {
    const panel = $("#labV3"), status = $("#labV3Status");
    const analyticsNode = $("#labV3Analytics"), evaluationNode = $("#labV3Evaluation");
    if (!panel || !status || !analyticsNode || !evaluationNode || !panel.open) return;
    const game = gameNow();
    status.textContent = "Đang tải dữ liệu Vietlott2 3.0…";
    const predictionNode = $("#labV3Prediction");
    const results = await Promise.allSettled([
      readJson("analytics_v3.json"),
      readJson("evaluation_v3.json"),
      readJson("predictions_v3_preview.json")
    ]);
    if (results[0].status === "fulfilled") {
      analyticsNode.innerHTML = renderAnalytics(results[0].value, game);
    } else {
      analyticsNode.textContent = "Chưa có analytics_v3.json. Cần chạy quy trình tạo bản chụp v3.";
    }
    if (results[1].status === "fulfilled") {
      evaluationNode.innerHTML = renderEvaluation(results[1].value, game);
    } else {
      evaluationNode.textContent = "Chưa có evaluation_v3.json. Cần chạy quy trình tạo bản chụp v3.";
    }
    if (predictionNode) {
      if (results[2].status === "fulfilled") {
        window.__vietlottV3Preview = results[2].value;
        predictionNode.innerHTML = renderPrediction(results[2].value, game);
        renderTracker(results[2].value, game);
      } else {
        predictionNode.textContent = "Chưa có predictions_v3_preview.json. Đây chỉ là bản xem trước, không phải vé đã khóa.";
        renderTracker(null, game);
      }
    }
    status.textContent = "Trò chơi " + game + " · " + new Date().toLocaleString("vi-VN");
  }
  document.addEventListener("toggle", event => {
    if (event.target?.id === "labV3" && event.target.open) refresh();
  }, true);
  document.addEventListener("click", event => {
    if (event.target.closest("#labV3Lock")) lockCurrentPrediction();
    if (event.target.closest("#labV3DeleteSelected")) deleteSelectedLocked();
    if (event.target.closest("#labV3SelectAll")) {
      const checked = event.target.checked;
      document.querySelectorAll("#labV3Tracker .lab-history-select").forEach(input => { input.checked = checked; });
    }
    if (event.target.closest("#gp button") && $("#labV3")?.open) {
      setTimeout(refresh, 100);
    }
  });
  window.VietlottV3Lab = {refresh};
})();