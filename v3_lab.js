/* Vietlott2 3.0 Lab: side-by-side, read-only display of versioned v3 outputs. */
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
  function renderPrediction(payload, game) {
    const data = payload?.games?.[game];
    if (!data) return '<p class="hint">Chưa có preview v3 cho game ' + esc(game) + '.</p>';
    const draw = (value) => {
      const match = String(value || "").match(/^(\\d{4})-(\\d{2})-(\\d{2})(?:T(\\d{2}))?$/);
      return match ? match[3] + "/" + match[2] + "/" + match[1] +
        (match[4] ? " · " + match[4] + "h" : "") : esc(value || "—");
    };
    const tickets = (data.tickets || []).map((ticket, index) => {
      const balls = (ticket.numbers || []).map(number =>
        '<span class="ball sm">' + esc(number) + '</span>'
      ).join(" ");
      const bonus = ticket.bonus == null ? "" :
        ' <b>+</b> <span class="ball sm gold">' + esc(ticket.bonus) + '</span>';
      return '<div class="ticket"><div class="tl"><b>Bộ ' + (index + 1) +
        ' · ' + esc(ticket.label) + '</b><span class="badge">' +
        esc(ticket.strategy) + '</span></div><div class="balls">' + balls +
        bonus + '</div></div>';
    }).join("");
    return '<p class="hint">Kỳ mục tiêu: <b>' + draw(data.target_draw) +
      '</b> · dữ liệu nguồn đến: ' + draw(data.source_latest_draw) +
      ' · pool ' + esc(data.parameters?.candidate_pool_per_strategy ?? "—") +
      ' ứng viên/chiến lược.</p>' + tickets +
      '<p class="hint">' + esc(data.disclaimer || "Preview nghiên cứu; không phải vé đã khóa.") + '</p>';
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
      '<p class="hint">Walk-forward ' + esc(data.draws_evaluated) +
        ' kỳ · pool ' + esc(data.candidate_pool_per_strategy) + ' ứng viên/chiến lược.</p>',
      '<div class="note"><b>Danh mục v3 — 5 vé</b><br>',
      'Có ít nhất một vé đạt ≥2 số chính: <b>' + pct(production.any_ticket_ge2_rate) + '</b><br>',
      'Random ghép chính xác độ phủ số: <b>' + pct(random.any_ticket_ge2_rate) + '</b><br>',
      'Chênh lệch v3 − random: <b>' + pp(paired.any_ticket_ge2_rate_diff) + '</b><br>',
      'CI95 xấp xỉ: ' + range(paired.any_ticket_ge2_rate_diff_ci95_normal) +
        ' · p=' + esc(paired.any_ticket_ge2_one_sided_p_approx) + ' · BH q=' + esc(mainQ ?? "—") + '</div>',
      bonus ? '<div class="note"><b>Bonus / số đặc biệt</b><br>V3: ' +
        pct(bonus.production_any_ticket_bonus_hit_rate) + ' · random cùng điều kiện: ' +
        pct(bonus.matched_random_any_ticket_bonus_hit_rate) + '<br>Chênh lệch: ' +
        pp(bonus.any_ticket_bonus_hit_rate_diff) + ' · BH q=' +
        esc(bonus.any_ticket_bonus_hit_bh_q_value ?? "—") + '</div>' : "",
      '<p class="hint">Random baseline giữ 5 vé, giới hạn overlap và số lượng số chính duy nhất được phủ giống hệt danh mục v3. Đối chứng được lấy mẫu dưới các ràng buộc này, không khẳng định phân phối đều trên mọi danh mục khả thi.</p>',
      '<p class="hint">Các p-value/CI dùng xấp xỉ chuẩn; kết quả lịch sử không chứng minh lợi thế ở kỳ quay tương lai. ' +
        esc(payload.multiple_testing?.interpretation || "") + '</p>'
    ].join("");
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
      analyticsNode.textContent = "Chưa có analytics_v3.json. Cần chạy workflow snapshot v3.";
    }
    if (results[1].status === "fulfilled") {
      evaluationNode.innerHTML = renderEvaluation(results[1].value, game);
    } else {
      evaluationNode.textContent = "Chưa có evaluation_v3.json. Cần chạy workflow snapshot v3.";
    }
    if (predictionNode) {
      predictionNode.innerHTML = results[2].status === "fulfilled"
        ? renderPrediction(results[2].value, game)
        : "Chưa có predictions_v3_preview.json. Đây chỉ là bản xem trước, không phải vé đã khóa.";
    }
    status.textContent = "Game " + game + " · " + new Date().toLocaleString("vi-VN");
  }
  document.addEventListener("toggle", event => {
    if (event.target?.id === "labV3" && event.target.open) refresh();
  }, true);
  document.addEventListener("click", event => {
    if (event.target.closest("#gp button") && $("#labV3")?.open) {
      setTimeout(refresh, 100);
    }
  });
  window.VietlottV3Lab = {refresh};
})();
