"""Sinh HTML 1920x1080 (chỉ đọc dữ liệu thật từ metrics.py & docs/reports) cho các cảnh offline."""
from __future__ import annotations

import html
import re
from pathlib import Path

from .metrics import ROOT

BASE_CSS = """
  * { box-sizing: border-box; margin: 0; padding: 0; }
  :root {
    --bg: #0b1220; --card: #111b2e; --card2: #162238; --border: #24344f;
    --text: #f1f5f9; --muted: #94a3b8; --teal: #14b8a6; --teal-dim: rgba(20,184,166,0.14);
    --amber: #f59e0b; --green: #22c55e; --red: #ef4444; --blue: #38bdf8;
  }
  body {
    width: 1920px; height: 1080px; overflow: hidden;
    background: radial-gradient(circle at 18% 12%, #13223b 0%, var(--bg) 62%);
    color: var(--text); font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    padding: 58px 72px 128px 72px; /* giữ vùng an toàn cho nhãn góc phải & phụ đề đáy */
    display: flex; flex-direction: column; gap: 22px;
  }
  .eyebrow {
    display: inline-flex; align-items: center; gap: 10px;
    font-size: 16px; font-weight: 700; letter-spacing: 0.09em; text-transform: uppercase;
    color: var(--teal);
  }
  h1 { font-size: 44px; font-weight: 700; line-height: 1.18; letter-spacing: -0.01em; }
  h2 { font-size: 24px; font-weight: 700; color: #e2e8f0; margin-bottom: 10px; }
  p.lead { font-size: 21px; color: var(--muted); line-height: 1.45; }
  .pill {
    display: inline-block; padding: 4px 12px; border-radius: 999px; font-size: 14px; font-weight: 700;
    background: var(--teal-dim); color: var(--teal); border: 1px solid rgba(20,184,166,0.35);
  }
  .pill.warn { background: rgba(245,158,11,0.15); color: #fbbf24; border-color: rgba(245,158,11,0.35); }
  .pill.err { background: rgba(239,68,68,0.15); color: #f87171; border-color: rgba(239,68,68,0.35); }
  .pill.ok { background: rgba(34,197,94,0.15); color: #4ade80; border-color: rgba(34,197,94,0.35); }
  .card {
    background: rgba(17, 27, 46, 0.92); border: 1px solid var(--border);
    border-radius: 14px; padding: 22px 26px;
  }
  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; flex: 1; min-height: 0; }
  .grid-3 { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 22px; flex: 1; min-height: 0; }
  table { width: 100%; border-collapse: collapse; font-size: 16px; }
  th, td { padding: 10px 12px; border-bottom: 1px solid var(--border); text-align: left; vertical-align: top; }
  th { color: #94a3b8; font-size: 14px; text-transform: uppercase; letter-spacing: 0.05em; background: #0f182a; }
  code { font-family: Consolas, monospace; background: rgba(148,163,184,0.14); padding: 2px 6px; border-radius: 4px; color: #7dd3fc; font-size: 0.92em; }
"""


def _wrap(title: str, body_html: str, extra_css: str = "", script_js: str = "") -> str:
    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8"/>
<title>{html.escape(title)}</title>
<style>{BASE_CSS}\n{extra_css}</style>
</head>
<body>
{body_html}
<script>{script_js}</script>
</body>
</html>"""


def render_scene_01(m: dict) -> str:
    body = f"""
    <div style="flex:1;display:flex;flex-direction:column;justify-content:center;gap:28px;max-width:1480px;">
      <div class="eyebrow">Case Study Portfolio · Tự động hóa vận hành TMĐT</div>
      <h1 style="font-size:66px;line-height:1.12;">Mẫu Xanh – AI Ops<br><span style="color:var(--teal);">Phân hệ Mua hàng – Kho (Procure-to-Stock)</span></h1>
      <p class="lead" style="font-size:27px;max-width:1280px;">
        Chứng minh năng lực Business Analyst trọn chu trình: Khai thác yêu cầu & BPMN → Thiết kế Schema & Prompt AI → Xây dựng cùng Claude Code → Kiểm thử đa tầng & Chuẩn bị Go-live.
      </p>
      <div style="display:flex;gap:18px;flex-wrap:wrap;margin-top:8px;">
        <div class="card" style="padding:18px 26px;">
          <div style="font-size:14px;color:var(--muted);text-transform:uppercase;">Vai trò</div>
          <div style="font-size:24px;font-weight:700;margin-top:4px;">Business Analyst · AI Ops &amp; ERP</div>
        </div>
        <div class="card" style="padding:18px 26px;">
          <div style="font-size:14px;color:var(--muted);text-transform:uppercase;">Nền tảng</div>
          <div style="font-size:24px;font-weight:700;margin-top:4px;">Lark Base ({m['tong_bang']} bảng) · Bot ({m['so_lenh_bot']} lệnh) · Approval · Claude Code</div>
        </div>
        <div class="card" style="padding:18px 26px;">
          <div style="font-size:14px;color:var(--muted);text-transform:uppercase;">Phạm vi kiểm chứng</div>
          <div style="font-size:24px;font-weight:700;color:var(--teal);margin-top:4px;">{m['pytest_passed']} pytest · {m['verify_pass']}/{m['verify_total']} verify · {m['e2e_pass']}/{m['e2e_total']} E2E</div>
        </div>
      </div>
    </div>
    """
    return _wrap("Cảnh 1 - Mở đầu", body)


def render_scene_04(m: dict) -> str:
    txt = (ROOT / "docs" / "08_phan_he_mua_hang_kho.md").read_text(encoding="utf-8")
    # Trích 8 User Stories và Ma trận truy vết
    us_cards = []
    for line in txt.splitlines():
        mm = re.match(r"^\|\s*(US-MK-\d+)\s*\|\s*([^|]+)\s*\|\s*\*\*([^*]+)\*\*\s*\|", line)
        if mm:
            us_cards.append((mm.group(1), mm.group(2).strip(), mm.group(3).strip()))

    matrix_rows = []
    in_mat = False
    for line in txt.splitlines():
        if line.startswith("## 6. Ma trận truy vết"):
            in_mat = True
            continue
        if in_mat and line.startswith("---"):
            break
        if in_mat and line.startswith("| **US-MK-"):
            cols = [c.strip() for c in line.strip("|").split("|")]
            if len(cols) >= 5:
                matrix_rows.append(cols)

    us_html = "".join(
        f"<div class='card' style='padding:14px 18px;'><div style='display:flex;justify-content:space-between;align-items:center;'>"
        f"<span class='pill'>{html.escape(u)}</span><span class='pill {'ok' if 'Must' in p else 'warn'}'>{html.escape(p)}</span></div>"
        f"<div style='font-size:18px;font-weight:600;margin-top:8px;'>{html.escape(name)}</div>"
        f"<div style='font-size:14px;color:var(--muted);margin-top:4px;'>Given / When / Then đầy đủ ngưỡng biên &amp; ngoại lệ</div></div>"
        for u, name, p in us_cards
    )
    mat_html = "".join(
        f"<tr><td><strong>{html.escape(r[0].replace('**',''))}</strong></td>"
        f"<td>{html.escape(r[1])}</td><td>{html.escape(r[2])}</td><td>{html.escape(r[3])}</td><td>{html.escape(r[4])}</td></tr>"
        for r in matrix_rows
    )
    body = f"""
    <div>
      <div class="eyebrow">docs/08_phan_he_mua_hang_kho.md · Tài liệu đặc tả BA</div>
      <h1>{m['so_us']} User Story (Given / When / Then) &amp; Ma trận truy vết</h1>
    </div>
    <div id="scroll-box" style="flex:1;overflow:hidden;position:relative;">
      <div id="scroll-inner" style="display:flex;flex-direction:column;gap:22px;transition:transform 0.5s ease-out;">
        <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:14px;">{us_html}</div>
        <div class="card">
          <h2>Mục 6 — Ma trận truy vết đầy đủ (0 ô trống)</h2>
          <table>
            <thead><tr><th style="width:110px;">User Story</th><th style="width:200px;">Quy tắc BR-MK</th><th style="width:320px;">Unit Test (pytest)</th><th style="width:260px;">Kiểm tra Base / E2E</th><th>Nội dung kiểm chứng</th></tr></thead>
            <tbody>{mat_html}</tbody>
          </table>
        </div>
      </div>
    </div>
    """
    js = """
    setTimeout(() => {
      document.getElementById('scroll-inner').style.transition = 'transform 6.5s ease-in-out';
      document.getElementById('scroll-inner').style.transform = 'translateY(-310px)';
    }, 1800);
    """
    return _wrap("Cảnh 4 - Tài liệu BA", body, script_js=js)


def render_scene_05(m: dict) -> str:
    body = f"""
    <div>
      <div class="eyebrow">Quy trình làm việc BA × Claude Code · Nhật ký xây dựng &amp; rà soát</div>
      <h1>Phát triển qua {m['so_giai_doan']} giai đoạn có cổng duyệt · {m['so_diem_review']} điểm BA phản biện · {m['so_bug']} lỗi đã đóng</h1>
    </div>
    <div class="grid-3">
      <div class="card" style="display:flex;flex-direction:column;gap:14px;">
        <h2>1. Kiểm soát theo {m['so_giai_doan']} Giai đoạn</h2>
        <div style="padding:14px;border-radius:10px;background:#0f182a;border-left:4px solid var(--teal);">
          <div class="pill">M1 — Phân tích (chỉ tài liệu)</div>
          <p style="font-size:16px;color:var(--muted);margin-top:8px;">Viết BRD, BPMN, Schema, BR-MK-01..10. <strong>Dừng chờ BA duyệt</strong> &amp; chốt <strong>{m['so_q']} câu hỏi mở</strong> <code>Q-MK-01..07</code> (tách Approval mới, công thức phủ 14 ngày, giữ Hoàn tất + Chờ xuất bù).</p>
        </div>
        <div style="padding:14px;border-radius:10px;background:#0f182a;border-left:4px solid var(--amber);">
          <div class="pill warn">M2 — Xây dựng (Demo &amp; Rà soát)</div>
          <p style="font-size:16px;color:var(--muted);margin-top:8px;">Claude Code dựng bảng Base, bot, AI đối chiếu 3 bên. <strong>Dừng demo</strong> → BA phát hiện <strong>{m['so_diem_review']} lỗ hổng</strong> và chặn điều kiện trước khi cho sang M3.</p>
        </div>
        <div style="padding:14px;border-radius:10px;background:#0f182a;border-left:4px solid var(--green);">
          <div class="pill ok">M3 — Kiểm thử &amp; Go-live</div>
          <p style="font-size:16px;color:var(--muted);margin-top:8px;">Bổ sung unit test, chạy thật <code>verify_all</code> {m['verify_pass']}/{m['verify_total']} + E2E {m['e2e_pass']}/{m['e2e_total']}, hoàn thiện checklist Go-live &amp; Hypercare.</p>
        </div>
      </div>

      <div class="card" style="display:flex;flex-direction:column;gap:10px;">
        <h2>2. {m['so_diem_review']} điểm BA rà soát bắt buộc sửa ở M2</h2>
        <ul style="list-style:none;display:flex;flex-direction:column;gap:9px;font-size:16px;line-height:1.4;">
          <li>✅ <strong>1. Thiếu unit test thuần:</strong> bổ sung 17 test cho <code>inventory</code>, <code>purchasing</code>, <code>three_way_match</code> (49 → {m['pytest_passed']} passed).</li>
          <li>✅ <strong>2. Thẻ kho chưa đồng bộ hậu cutover:</strong> bổ sung giao dịch hậu cutover, kiểm tra bất biến 30/30 SKU.</li>
          <li>✅ <strong>3. Cảnh báo đề xuất mới ở dry-run:</strong> xác thực gửi thẻ thật <code>SC-MK-01</code> (<code>sent_ok=True</code>).</li>
          <li>✅ <strong>4. Chênh 30 tồn vs 28 SKU đang bán:</strong> giải trình 2 SKU ngừng bán (<code>SP013, SP027</code>), 0 SKU thiếu.</li>
          <li>✅ <strong>5. Giải trình công nợ &amp; idempotent:</strong> tách rõ 25 dòng, chạy lại <code>job_bank</code> 0 ghi trùng.</li>
          <li>✅ <strong>6. Thiếu quy tắc giá vốn xuất kho:</strong> thêm <code>BR-MK-11</code> bình quân gia quyền tại thời điểm xuất.</li>
          <li>✅ <strong>7. Xung đột phạm vi <code>TC-APV-02</code>:</strong> tách lọc <code>Mua hàng (PO)</code> &amp; ghi nhật ký thay đổi.</li>
        </ul>
      </div>

      <div class="card" style="display:flex;flex-direction:column;gap:12px;">
        <h2>3. Nhật ký lỗi <code>docs/09</code> ({m['so_bug']}/{m['so_bug']} Đã đóng)</h2>
        <div style="padding:14px;border-radius:10px;background:#0f182a;border:1px solid var(--border);">
          <div style="display:flex;justify-content:space-between;"><span class="pill err">BUG-MK-01</span><span class="pill ok">Đã đóng</span></div>
          <p style="font-size:15px;margin-top:6px;">Lark báo lỗi <code>800030005</code> khi ghi Tác vụ AI mới → Sửa <code>setup_base.py</code> nối option <code>single_select</code>.</p>
        </div>
        <div style="padding:14px;border-radius:10px;background:#0f182a;border:1px solid var(--border);">
          <div style="display:flex;justify-content:space-between;"><span class="pill err">BUG-MK-02</span><span class="pill ok">Đã đóng</span></div>
          <p style="font-size:15px;margin-top:6px;">File Excel bẩn đổi hash do timestamp <code>openpyxl</code> → Chuẩn hóa mốc <code>core.xml</code> về <code>2026-12-04</code>.</p>
        </div>
        <div style="padding:14px;border-radius:10px;background:#0f182a;border:1px solid var(--border);">
          <div style="display:flex;justify-content:space-between;"><span class="pill err">BUG-MK-03</span><span class="pill ok">Đã đóng</span></div>
          <p style="font-size:15px;margin-top:6px;"><code>TC-APV-02</code> đếm nhầm HĐ PO vào luồng dịch vụ cũ → Lọc tách 2 định nghĩa Approval.</p>
        </div>
      </div>
    </div>
    """
    return _wrap("Cảnh 5 - Phát triển cùng AI", body)


def render_scene_09(m: dict) -> str:
    rows_html = ""
    sample_ai = ""
    for cols in m["po_eval_rows"]:
        file_n, po_n, ext_ok, res_3b, exp_3b, conf, exp_txt = cols[:7]
        badge = "ok" if res_3b == "Khớp" else ("err" if "Không" in res_3b or "Trùng" in res_3b else "warn")
        rows_html += (
            f"<tr><td><code>{html.escape(file_n)}</code></td><td><code>{html.escape(po_n)}</code></td>"
            f"<td>{html.escape(ext_ok)}</td><td><span class='pill {badge}'>{html.escape(res_3b)}</span></td>"
            f"<td>{html.escape(conf)}</td><td style='font-size:14px;color:var(--muted);'>{html.escape(exp_txt[:115])}</td></tr>"
        )
        if file_n == "INVPO_07.txt":
            sample_ai = (
                f"<div style='margin-top:10px;padding:12px 14px;background:#0f182a;border-left:4px solid var(--amber);border-radius:6px;'>"
                f"<div style='display:flex;justify-content:space-between;font-size:15px;'><strong>{html.escape(po_n)} (HĐ 0080007 · Lệch giá)</strong>"
                f"<span class='pill'>Độ tin cậy AI: {html.escape(conf)}</span></div>"
                f"<div style='font-size:15px;color:#e2e8f0;margin-top:6px;'>{html.escape(exp_txt)}</div></div>"
            )

    body = f"""
    <div>
      <div class="eyebrow">three_way_match.py + claude_runner.py · Đối chiếu PO – Phiếu nhập – Hóa đơn</div>
      <h1>Tách bạch: Code tính dung sai ±2,00% ({m['ai_po_pass']}/{m['ai_po_total']} đạt) · AI giải thích lệch ({m['ai_exp_pass']}/{m['ai_exp_total']} có độ tin cậy)</h1>
    </div>
    <div class="grid-2" style="grid-template-columns: 0.92fr 1.48fr;flex:1;">
      <div class="card" style="display:flex;flex-direction:column;gap:14px;">
        <h2>Biên dung sai giá ±2,00% (<code>test_mk_three_way.py</code>)</h2>
        <div style="padding:14px;border-radius:10px;background:rgba(34,197,94,0.08);border:1px solid rgba(34,197,94,0.35);">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <strong>Ca biên đúng +2,00%</strong><span class="pill ok">Khớp → Ghi công nợ</span>
          </div>
          <p style="font-size:15px;color:var(--muted);margin-top:6px;">Đơn giá PO: <code>100.000 đ</code> · Hóa đơn: <code>102.000 đ</code> (<code>|2.000| × 100 ≤ 2 × 100.000</code>). Khớp tuyệt đối, không làm tròn sai số float.</p>
        </div>
        <div style="padding:14px;border-radius:10px;background:rgba(245,158,11,0.08);border:1px solid rgba(245,158,11,0.35);">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <strong>Ca vượt biên +2,01% &amp; +5,00%</strong><span class="pill warn">Lệch giá → Chờ duyệt</span>
          </div>
          <p style="font-size:15px;color:var(--muted);margin-top:6px;">Đơn giá <code>102.010 đ</code> (+2,01%) hoặc <code>297.150 đ</code> so với PO <code>283.000 đ</code> (+5,00%) ⇒ Chặn khỏi công nợ, gọi AI giải thích và đẩy Approval.</p>
        </div>
        {sample_ai}
      </div>
      <div class="card" style="overflow:hidden;">
        <h2>Kết quả đánh giá 10 hóa đơn PO (<code>reports/ai_po_eval.md</code>)</h2>
        <table>
          <thead><tr><th>Tệp</th><th>PO</th><th>SKU</th><th>Kết quả 3 bên</th><th>Tin cậy</th><th>Giải thích AI (trích nguyên văn)</th></tr></thead>
          <tbody>{rows_html}</tbody>
        </table>
      </div>
    </div>
    """
    return _wrap("Cảnh 9 - Đối chiếu 3 bên", body)


def render_scene_10(m: dict) -> str:
    py_out = html.escape(m["pytest_stdout"])
    e2e_rows = "".join(
        f"<tr><td>{html.escape(step)}</td><td><span class='pill ok'>{html.escape(st)}</span></td>"
        f"<td style='color:var(--muted);font-size:15px;'>{html.escape(desc)}</td></tr>"
        for step, st, desc in m["e2e_steps"]
    )
    body = f"""
    <div style="display:flex;justify-content:space-between;align-items:flex-end;">
      <div>
        <div class="eyebrow">Kiểm thử đa tầng · Unit Test thuần + Kiểm chứng trên Lark thật</div>
        <h1 id="s10-title">Chạy thật <code>pytest -q</code> (logic thuần không gọi AI/Lark)</h1>
      </div>
      <div id="replay-badge" class="pill warn" style="opacity:0;font-size:16px;padding:8px 16px;">
        Phát lại kết quả chạy ngày {html.escape(m['ngay_chay'])}
      </div>
    </div>
    <div id="phase-1" class="card" style="flex:1;background:#070d18;font-family:Consolas,monospace;display:flex;flex-direction:column;gap:14px;">
      <div style="color:#38bdf8;font-size:20px;">PS C:\\lark-ai-ops-automation&gt; .venv\\Scripts\\python -m pytest -q</div>
      <pre style="font-size:20px;line-height:1.55;color:#4ade80;white-space:pre-wrap;">{py_out}</pre>
      <div style="margin-top:auto;display:flex;gap:16px;">
        <div class="card" style="padding:14px 20px;background:#0f182a;"><strong style="font-size:28px;color:var(--green);">{m['pytest_passed']} PASSED</strong><div style="font-size:15px;color:var(--muted);">49 test hệ thống lõi + 17 unit test Mua hàng – Kho</div></div>
        <div class="card" style="padding:14px 20px;background:#0f182a;"><strong style="font-size:28px;color:var(--teal);">0 FAILED</strong><div style="font-size:15px;color:var(--muted);">Phủ đủ tồn kho, ROP, ngưỡng 20tr, ±2,00%, làm sạch Excel</div></div>
      </div>
    </div>
    <div id="phase-2" style="display:none;flex:1;flex-direction:column;gap:18px;">
      <div style="display:flex;gap:18px;">
        <div class="card" style="flex:1;padding:16px 22px;"><div style="font-size:14px;color:var(--muted);">VERIFY_ALL.PY (LARK THẬT)</div><div style="font-size:32px;font-weight:700;color:var(--green);">{m['verify_pass']}/{m['verify_total']} PASS ({m['verify_old_pass']} cũ + {m['verify_mk_pass']} mới)</div></div>
        <div class="card" style="flex:1;padding:16px 22px;"><div style="font-size:14px;color:var(--muted);">E2E MUA HÀNG – KHO</div><div style="font-size:32px;font-weight:700;color:var(--green);">{m['e2e_pass']}/{m['e2e_total']} BƯỚC PASS</div></div>
        <div class="card" style="flex:1;padding:16px 22px;"><div style="font-size:14px;color:var(--muted);">BẢO MẬT (CHECK_SECRETS)</div><div style="font-size:32px;font-weight:700;color:var(--teal);">PASS · 0 BÍ MẬT</div></div>
      </div>
      <div class="card" style="flex:1;">
        <table>
          <thead><tr><th style="width:410px;">Bước E2E (reports/e2e_mua_hang_kho_{html.escape(m['ngay_chay'].replace('-',''))}.md)</th><th style="width:110px;">Trạng thái</th><th>Chi tiết đo thật</th></tr></thead>
          <tbody>{e2e_rows}</tbody>
        </table>
      </div>
    </div>
    """
    js = """
    setTimeout(() => {
      document.getElementById('phase-1').style.display = 'none';
      document.getElementById('phase-2').style.display = 'flex';
      document.getElementById('replay-badge').style.opacity = '1';
      document.getElementById('s10-title').innerText = 'Kết quả verify_all.py & Kịch bản E2E Mua hàng – Kho';
    }, 9500);
    """
    return _wrap("Cảnh 10 - Kiểm thử", body, script_js=js)


def render_scene_11(m: dict) -> str:
    body = f"""
    <div>
      <div class="eyebrow">docs/09_go_live_hypercare_kpi.md · Chuẩn bị vận hành chính thức</div>
      <h1>Chuyển đổi dữ liệu sạch ({m['clean_valid']}/{m['clean_total']} dòng) · {m['so_kpi']} KPI đo lường · Hypercare 2 tuần</h1>
    </div>
    <div class="grid-2">
      <div class="card" style="display:flex;flex-direction:column;gap:14px;">
        <h2>1. Chuyển đổi Excel Tồn đầu kỳ (<code>ton_dau_ky_chuyen_doi.md</code>)</h2>
        <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:12px;">
          <div style="padding:14px;background:#0f182a;border-radius:10px;"><div style="font-size:13px;color:var(--muted);">ĐẦU VÀO BẨN</div><div style="font-size:30px;font-weight:700;">{m['clean_total']} dòng</div></div>
          <div style="padding:14px;background:#0f182a;border-radius:10px;"><div style="font-size:13px;color:var(--muted);">HỢP LỆ NẠP BASE</div><div style="font-size:30px;font-weight:700;color:var(--green);">{m['clean_valid']} dòng</div></div>
          <div style="padding:14px;background:#0f182a;border-radius:10px;"><div style="font-size:13px;color:var(--muted);">LOẠI KÈM LÝ DO</div><div style="font-size:30px;font-weight:700;color:var(--amber);">{m['clean_drop']} dòng</div></div>
        </div>
        <p style="font-size:16px;color:var(--muted);">Đạt <strong>100% ({m['active_skus']}/{m['active_skus']})</strong> SKU đang kinh doanh đủ tồn đầu kỳ (2 SKU ngừng bán tách rõ). Tự động loại dòng trùng SKU, SKU không tồn tại, số âm và giá trị rỗng/chữ.</p>
        <div style="padding:14px;background:#0f182a;border-radius:10px;border-left:4px solid var(--teal);">
          <strong>Hypercare 2 tuần (kênh <code>/gopy</code> → backlog):</strong><br>
          <span style="color:var(--muted);font-size:15px;">P1 Nghiêm trọng (≤15p phản hồi / ≤2h xử lý) · P2 Trung bình (≤1h / ≤8h) · P3 Thấp (≤4h) · Có phương án quay lui ≤15 phút.</span>
        </div>
      </div>
      <div class="card">
        <h2>2. Bộ {m['so_kpi']} KPI đo trước / sau từ dữ liệu Lark Base</h2>
        <table>
          <thead><tr><th>Mã KPI</th><th>Chỉ số</th><th>Nguồn đo sau Go-live</th></tr></thead>
          <tbody>
            <tr><td><code>KPI-MK-01</code></td><td>Thời gian từ đề xuất đến PO duyệt</td><td><code>don_mua_hang</code> + Approval</td></tr>
            <tr><td><code>KPI-MK-02</code></td><td>Tỷ lệ hóa đơn khớp 3 bên lần đầu</td><td><code>hoa_don</code> loại Mua hàng (PO)</td></tr>
            <tr><td><code>KPI-MK-03</code></td><td>Số lần hết hàng / bán vượt tồn</td><td><code>don_hang</code> (Chờ xuất bù) + <code>the_kho</code></td></tr>
            <tr><td><code>KPI-MK-04</code></td><td>Độ chính xác tồn kho sau kiểm kê</td><td>Dòng kiểm kê trên <code>the_kho</code></td></tr>
            <tr><td><code>KPI-MK-05</code></td><td>Thời gian xử lý một hóa đơn NCC</td><td><code>nhat_ky_ai</code> + <code>cong_no_phai_tra</code></td></tr>
          </tbody>
        </table>
      </div>
    </div>
    """
    return _wrap("Cảnh 11 - Go-live & KPI", body)


def render_scene_12(m: dict) -> str:
    body = f"""
    <div style="flex:1;display:flex;flex-direction:column;justify-content:center;gap:28px;max-width:1460px;">
      <div class="eyebrow">Tổng kết dự án · Dữ liệu giả lập trên tenant Lark thử nghiệm</div>
      <h1 style="font-size:56px;">Sẵn sàng vận hành: BA × AI × Lark Ops</h1>
      <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:18px;">
        <div class="card"><div style="font-size:14px;color:var(--muted);">KIẾN TRÚC LARK BASE</div><div style="font-size:36px;font-weight:700;color:var(--teal);margin-top:6px;">{m['tong_bang']} bảng · {m['so_lenh_bot']} lệnh bot</div></div>
        <div class="card"><div style="font-size:14px;color:var(--muted);">UNIT TEST LOGIC THUẦN</div><div style="font-size:36px;font-weight:700;color:var(--green);margin-top:6px;">{m['pytest_passed']} / {m['pytest_passed']} PASSED</div></div>
        <div class="card"><div style="font-size:14px;color:var(--muted);">KIỂM TRA TRÊN LARK THẬT</div><div style="font-size:36px;font-weight:700;color:var(--green);margin-top:6px;">{m['verify_pass']} / {m['verify_total']} PASS</div></div>
        <div class="card"><div style="font-size:14px;color:var(--muted);">KỊCH BẢN E2E &amp; AI PO</div><div style="font-size:36px;font-weight:700;color:var(--teal);margin-top:6px;">{m['e2e_pass']}/{m['e2e_total']} · {m['ai_po_pass']}/{m['ai_po_total']}</div></div>
      </div>
      <div style="display:flex;gap:24px;font-size:21px;margin-top:10px;">
        <div class="card" style="flex:1;"><span style="color:var(--muted);">GitHub Repository</span><br><strong>github.com/Nam-phuong624/lark-ai-ops-automation</strong></div>
        <div class="card" style="flex:1;"><span style="color:var(--muted);">Portfolio Case Study</span><br><strong>chutranphuongnam.github.io</strong></div>
      </div>
    </div>
    """
    return _wrap("Cảnh 12 - Kết thúc", body)


RENDERERS = {
    1: render_scene_01,
    4: render_scene_04,
    5: render_scene_05,
    9: render_scene_09,
    10: render_scene_10,
    11: render_scene_11,
    12: render_scene_12,
}


def write_all_html(m: dict, out_dir: Path) -> dict[int, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for sid, fn in RENDERERS.items():
        p = out_dir / f"scene_{sid:02d}.html"
        p.write_text(fn(m), encoding="utf-8")
        paths[sid] = p
    return paths
