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
    if (!data) return '<p class="hint">Chưa có bản xem trước v3 cho game ' + esc(game) + '.</p>';
    const draw = (value) => {
      const match = String(value || "").match(/^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}))?$/);
      return match ? match[3] + "/" + match[2] + "/" + match[1] +
        (match[4] ? " · " + match[4] + "h" : "") : esc(value || "—");
    };
    const renderTicket = (ticket, index, kind) => {
      const balls = (ticket.numbers || []).map(number =>
        '<span class="ball sm">' + esc(number) + '</span>'
      ).join(" ");
      const bonus = ticket.bonus == null ? "" :
        ' <b>+</b> <span class="ball sm gold">' + esc(ticket.bonus) + '</span>';
      const strategy = ticket.strategy
        ? '<span class="badge">' + esc(ticket.strategy) + '</span>' : "";
      const klass = kind === "v3" ? "ticket v3-ticket" : "ticket legacy-ticket";
      const heading = kind === "v3"
        ? "Bộ " + (index + 1) + " · " + esc(ticket.label || "Chiến lược")
        : esc(ticket.label || ("Dãy " + (index + 1)));
      return '<div class="' + klass + '"><div class="tl"><b>' + heading +
        '</b>' + strategy + '</div><div class="balls">' + balls + bonus + '</div></div>';
    };
    const tickets = (data.tickets || []).map((ticket, index) =>
      renderTicket(ticket, index, "v3")
    ).join("");
    const legacy = data.legacy_methods || {};
    const renderLegacyGroup = (key, title, className, subtitle) => {
      const group = legacy[key];
      if (!group || !Array.isArray(group.tickets)) {
        return '<p class="hint">Chưa có bản xem trước ' + esc(title) + '.</p>';
      }
      const items = group.tickets.map((ticket, index) =>
        renderTicket(ticket, index, "legacy")
      ).join("");
      const detail = key === "lottery_cage_hard"
        ? "Cửa sổ Hard: " + esc(group.window ?? 20) + " kỳ gần nhất."
        : "Bốc đều, không ép các dãy khác nhau.";
      return '<div class="legacy-method ' + className + '"><div class="tl"><b>' +
        esc(title) + '</b><span class="badge">' + esc(subtitle) +
        '</span></div><p class="hint">' + detail +
        ' Mặc định không bắt buộc các dãy khác nhau.</p>' + items + '</div>';
    };
    const legacyHtml = legacy.lottery_cage && legacy.lottery_cage_hard
      ? '<section id="labV3LegacyPreview" class="xt"><b>Hai phương pháp Lồng cầu cũ</b>' +
        '<p class="hint">Tái lập quy tắc sinh số trong index.html. Đây là bản xem trước phục vụ nghiên cứu, không ghi vào lịch sử vé đã khóa.</p>' +
        renderLegacyGroup("lottery_cage", "Lồng cầu", "legacy-method--cage", "Ngẫu nhiên đều") +
        renderLegacyGroup("lottery_cage_hard", "Lồng cầu Hard", "legacy-method--hard", "5 bộ trọng số") +
        '</section>'
      : '<p class="hint">Bản chụp dữ liệu chưa có bản xem trước Lồng cầu cũ; cần chạy lại bộ xuất bản bản chụp dữ liệu.</p>';
    return '<p class="hint">Kỳ mục tiêu: <b>' + draw(data.target_draw) +
      '</b> · dữ liệu nguồn đến: ' + draw(data.source_latest_draw) +
      ' · tập ứng viên ' + esc(data.parameters?.candidate_pool_per_strategy ?? "—") +
      ' ứng viên/chiến lược.</p>' +
      '<section id="labV3CurrentPreview"><b>Bộ máy dự đoán v3 — 5 dãy</b>' +
      tickets + '</section>' + legacyHtml +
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
    const legacy = data.legacy_method_comparison;
    const legacySnapshotReady = payload.legacy_multiple_testing?.family_size === 3 &&
      ["655", "645", "535"].every(code => {
        const metric = payload.games?.[code]?.legacy_method_comparison
          ?.paired_comparisons?.hard_minus_cage?.any_ticket_ge2;
        return metric?.two_sided_p_approx != null && metric?.bh_q_value != null;
      });
    const methodSummary = (name, method) => {
      if (!method) return "";
      const meanHits = method.mean_hits_per_ticket == null
        ? "—" : Number(method.mean_hits_per_ticket).toFixed(3);
      return '<div class="nrow"><b>' + esc(name) + '</b><p class="hint">' +
        'Có vé trúng ≥2 số chính: <b>' + pct(method.any_ticket_ge2_rate) + '</b>' +
        ' · Có ít nhất một vé trúng giải: <b>' + pct(method.any_ticket_prize_rate) + '</b><br>' +
        'Giải nhất trở lên: ' + pct(method.first_prize_or_better_rate) +
        ' · Jackpot/Độc đắc: ' + pct(method.top_prize_rate) +
        ' · Bình quân số trúng/vé: ' + esc(meanHits) + '</p></div>';
    };
    const legacyComparison = legacySnapshotReady && legacy?.paired_comparisons ? (() => {
      const comparisons = legacy.paired_comparisons;
      // The Hard-versus-cage comparison displays the two-sided p-value produced by the walk-forward evaluation.
      const line = (label, key) => {
        const metric = comparisons[key]?.any_ticket_ge2;
        if (!metric) return "";
        return '<p class="hint"><b>' + esc(label) + ':</b> ' +
          pp(metric.rate_diff) + ' · CI95 ' + range(metric.ci95_normal) +
          ' · p hai phía=' + esc(metric.two_sided_p_approx ?? "—") +
          ' · BH q=' + esc(metric.bh_q_value ?? "—") + '</p>';
      };
      return '<section id="labV3LegacyEvaluation" class="note"><b>Kiểm định hồi cứu Lồng cầu cũ — cùng 5 vé mỗi kỳ</b>' +
        '<p class="hint">Kiểm định cuốn chiếu ' + esc(legacy.draws_evaluated) +
        ' kỳ · ' + esc(legacy.protocol?.simulations_per_target) +
        ' mô phỏng/ngày mục tiêu · Hard dùng cửa sổ ' +
        esc(legacy.protocol?.legacy_hard_window ?? 20) + ' kỳ.</p>' +
        methodSummary("Lồng cầu — ngẫu nhiên đều", legacy.lottery_cage) +
        methodSummary("Lồng cầu Hard — ngẫu nhiên có trọng số", legacy.lottery_cage_hard) +
        methodSummary("Bộ máy dự đoán v3", legacy.v3_current) +
        '<b>So sánh khả năng có ít nhất một vé trúng từ 2 số chính</b>' +
        line("Hard − Lồng cầu (p hai phía)", "hard_minus_cage") +
        '<p class="hint">V3 có độ phủ số và giới hạn trùng khác hai phương pháp cũ, nên tỷ lệ V3 ở trên chỉ mang tính mô tả trong bảng này. V3 được kiểm định bằng đối chứng ngẫu nhiên ghép đúng độ phủ ở phần trên.</p>' +
        '<p class="hint">Q-value đã hiệu chỉnh Benjamini–Hochberg trên 3 phép so sánh Hard-vs-Lồng-cầu (mỗi game một phép). Python dùng PRNG có seed để tái lập phân phối lấy mẫu, không tái tạo đúng chuỗi crypto ngẫu nhiên từng lần bấm trên trình duyệt.</p></section>';
    })() : '<section id="labV3LegacyEvaluation" class="note"><b>Kiểm định hồi cứu Lồng cầu cũ</b><p class="hint">Bản chụp dữ liệu p hai phía / nhóm BH gồm 3 giả thuyết đang chờ bộ xuất bản cập nhật. Tạm ẩn q-value của bản chụp cũ để tránh diễn giải sai; các dãy bản xem trước vẫn hoạt động.</p></section>';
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
      legacyComparison,
      '<p class="hint">Các p-value/khoảng tin cậy dùng xấp xỉ chuẩn; kết quả lịch sử không chứng minh lợi thế ở kỳ quay tương lai. ' +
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
      analyticsNode.textContent = "Chưa có analytics_v3.json. Cần chạy quy trình tạo bản chụp v3.";
    }
    if (results[1].status === "fulfilled") {
      evaluationNode.innerHTML = renderEvaluation(results[1].value, game);
    } else {
      evaluationNode.textContent = "Chưa có evaluation_v3.json. Cần chạy quy trình tạo bản chụp v3.";
    }
    if (predictionNode) {
      predictionNode.innerHTML = results[2].status === "fulfilled"
        ? renderPrediction(results[2].value, game)
        : "Chưa có predictions_v3_preview.json. Đây chỉ là bản xem trước, không phải vé đã khóa.";
    }
    status.textContent = "Trò chơi " + game + " · " + new Date().toLocaleString("vi-VN");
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
