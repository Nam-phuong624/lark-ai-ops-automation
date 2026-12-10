"""Bước B — Ghi hình các cảnh video demo bằng Playwright (chạy nền headless + hỗ trợ --login & --scene N).

Cách dùng:
  python scripts/video/record_demo.py --login        # Mở trình duyệt có giao diện 1 lần để đăng nhập Lark Web
  python scripts/video/record_demo.py --local-only   # Quay các cảnh offline (1,3,4,5,9,10,11,12)
  python scripts/video/record_demo.py --scene 6      # Quay riêng cảnh N (1..12)
  python scripts/video/record_demo.py                # Quay toàn bộ các cảnh cần ghi
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.video.html_scenes import write_all_html  # noqa: E402
from scripts.video.metrics import collect_live_metrics  # noqa: E402

TMP_VIDEO = ROOT / ".tmp_video"
PROFILE_DIR = TMP_VIDEO / "pw_profile"
RAW_DIR = TMP_VIDEO / "raw"
HTML_DIR = TMP_VIDEO / "html"
LOG_PATH = RAW_DIR / "record_log.json"
METRICS_PATH = RAW_DIR / "metrics.json"

LOCAL_SCENES = [1, 3, 4, 5, 9, 10, 11, 12]
LARK_SCENES = [6, 7, 8]
ALL_RECORD_SCENES = [1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]

DURATIONS = {
    1: 5.5,
    3: 15.5,
    4: 10.5,
    5: 15.5,
    6: 25.5,
    7: 25.5,
    8: 20.5,
    9: 15.5,
    10: 20.5,
    11: 10.5,
    12: 5.5,
}


def _load_ids_safe() -> dict:
    p = ROOT / "config" / "base_ids.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _lark_urls() -> dict[str, str]:
    ids = _load_ids_safe()
    base_url = ids.get("base_url", "")
    parsed = urllib.parse.urlparse(base_url)
    origin = f"{parsed.scheme}://{parsed.netloc}" if parsed.netloc else ""
    the_kho_tid = ((ids.get("tables") or {}).get("the_kho") or {}).get("table_id", "")
    the_kho_vid = ((ids.get("views") or {}).get("the_kho") or {}).get("Tồn kho theo SKU", "")
    po_tid = ((ids.get("tables") or {}).get("don_mua_hang") or {}).get("table_id", "")
    return {
        "base": base_url,
        "the_kho": f"{base_url}?table={the_kho_tid}&view={the_kho_vid}" if the_kho_tid else base_url,
        "don_mua_hang": f"{base_url}?table={po_tid}" if po_tid else base_url,
        "messenger": f"{origin}/next/messenger/" if origin else "",
        "approval": f"{origin}/approval/" if origin else "",
    }


def _inject_privacy_blur(page: Page) -> None:
    """Che thông tin nhạy cảm (avatar, email, tên miền/profile, ID thanh điều hướng) trên Lark Web."""
    css = """
    [class*="avatar"], [data-testid*="avatar"], [class*="UserInfo"], [class*="user-info"],
    [class*="tenant"], [class*="Tenant"], [class*="email"], [class*="profile-trigger"],
    .ud__avatar, .lark-avatar, .suite-header-user {
      filter: blur(12px) !important;
    }
    """
    try:
        page.add_style_tag(content=css)
    except Exception:
        pass


def _detect_lark_block(page: Page) -> str | None:
    """Kiểm tra trang Lark Web có bị chuyển về đăng nhập hoặc CAPTCHA/chặn không."""
    url = (page.url or "").lower()
    try:
        body_txt = (page.inner_text("body") or "").lower()[:2000]
    except Exception:
        body_txt = ""
    if any(k in url for k in ("passport", "accounts", "/login", "auth")):
        return "NEEDS_LOGIN"
    if any(k in body_txt for k in ("captcha", "verify you are human", "xác minh", "quét mã qr", "scan qr code", "sign in to lark", "đăng nhập")):
        if "captcha" in body_txt or "verify you are human" in body_txt or "xác minh" in body_txt:
            return "BLOCKED_CAPTCHA"
        return "NEEDS_LOGIN"
    if "not supported" in body_txt or "không hỗ trợ trình duyệt" in body_txt:
        return "BLOCKED_BROWSER"
    return None


def _launch_ctx(pw, *, headless: bool, record: bool, window_minimized_hint: bool = False):
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    args = []
    if not headless and window_minimized_hint:
        args.append("--window-size=960,540")
    kwargs = dict(
        user_data_dir=str(PROFILE_DIR),
        headless=headless,
        viewport={"width": 1920, "height": 1080},
        locale="vi-VN",
        timezone_id="Asia/Ho_Chi_Minh",
        args=args,
    )
    if record:
        kwargs["record_video_dir"] = str(RAW_DIR)
        kwargs["record_video_size"] = {"width": 1920, "height": 1080}
    return pw.chromium.launch_persistent_context(**kwargs)


def run_login() -> int:
    urls = _lark_urls()
    if not urls["base"]:
        print("LOI: Chưa có base_url trong config/base_ids.json", flush=True)
        return 1
    import shutil
    if PROFILE_DIR.exists():
        shutil.rmtree(PROFILE_DIR, ignore_errors=True)
    print("Đang mở trình duyệt Lark Web để bạn đăng nhập 1 lần vào persistent profile...", flush=True)
    print("Sau khi đăng nhập xong và thấy Base 'Mẫu Xanh – AI Ops', hãy đóng cửa sổ trình duyệt để lưu phiên.", flush=True)
    with sync_playwright() as pw:
        ctx = _launch_ctx(pw, headless=False, record=False)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(urls["base"], wait_until="domcontentloaded", timeout=60000)
        try:
            while ctx.pages and any(not p.is_closed() for p in ctx.pages):
                alive = [p for p in ctx.pages if not p.is_closed()]
                alive[-1].wait_for_timeout(500)
        except Exception:
            pass
        try:
            ctx.close()
        except Exception:
            pass
    print("Đã đóng trình duyệt và lưu persistent profile tại .tmp_video/pw_profile/.", flush=True)
    (PROFILE_DIR / ".lark_logged_in").write_text("ok", encoding="utf-8")
    return 0


def _save_video(page: Page, dest: Path) -> None:
    vid = page.video
    page.close()
    if vid:
        src_vid = Path(vid.path())
        if dest.exists():
            dest.unlink()
        src_vid.rename(dest)


def _record_local_scene(pw, sid: int, html_paths: dict[int, Path]) -> tuple[bool, str]:
    dest = RAW_DIR / f"scene_{sid:02d}.webm"
    ctx = _launch_ctx(pw, headless=True, record=True)
    try:
        page = ctx.new_page()
        if sid == 3:
            bpmn_url = (ROOT / "docs" / "bpmn" / "mua_hang_kho_bpmn.html").resolve().as_uri()
            page.goto(bpmn_url, wait_until="load", timeout=30000)
            time.sleep(1.0)
            # Bật node điểm nghẽn As-Is (5s)
            pain = page.locator(".bpmn-node").nth(1)
            if pain.count() > 0:
                pain.click()
            time.sleep(4.2)
            # Lần lượt tab MK1, MK2, MK3
            tabs = page.locator("button.tab-btn")
            for idx in (1, 2, 3):
                if tabs.count() > idx:
                    tabs.nth(idx).click()
                time.sleep(3.4)
        else:
            page.goto(html_paths[sid].resolve().as_uri(), wait_until="load", timeout=30000)
            time.sleep(DURATIONS[sid])
        _save_video(page, dest)
        return True, f"OK -> {dest.name}"
    except Exception as e:
        return False, f"ERR: {type(e).__name__}: {str(e)[:200]}"
    finally:
        ctx.close()


def _recall_bot_messages(mids: list[str]) -> int:
    if not mids:
        return 0
    from aiops.lark_client import request
    recalled = 0
    for mid in mids:
        try:
            r = request("DELETE", f"/open-apis/im/v1/messages/{mid}")
            if r.get("code") == 0:
                recalled += 1
        except Exception:
            pass
    return recalled


def _record_lark_scene_attempt(pw, sid: int, metrics: dict, *, headless: bool) -> tuple[str, str]:
    """Trả (status, detail): OK | NEEDS_LOGIN | BLOCKED_CAPTCHA | BLOCKED_BROWSER | ERR."""
    urls = _lark_urls()
    dest = RAW_DIR / f"scene_{sid:02d}.webm"
    ctx = _launch_ctx(pw, headless=headless, record=True, window_minimized_hint=not headless)
    bot_proc = None
    bot_msg_ids: list[str] = []
    try:
        page = ctx.new_page()
        if sid == 6:
            page.goto(urls["the_kho"], wait_until="domcontentloaded", timeout=45000)
            time.sleep(4.0)
            blk = _detect_lark_block(page)
            if blk:
                page.close()
                return blk, f"Lark Web chặn hoặc yêu cầu đăng nhập ({blk})"
            _inject_privacy_blur(page)
            time.sleep(5.5)
            page.goto(urls["don_mua_hang"], wait_until="domcontentloaded", timeout=45000)
            time.sleep(3.0)
            _inject_privacy_blur(page)
            time.sleep(5.0)
            # Mở Dashboard "Tổng quan vận hành" qua sidebar nếu thấy hoặc quay Base
            dash = page.get_by_text("Tổng quan vận hành").first
            if dash.count() > 0:
                dash.click()
                time.sleep(7.5)
            else:
                time.sleep(7.5)
            _save_video(page, dest)
            return "OK", f"OK ({'headless' if headless else 'headed'}) -> {dest.name}"

        if sid == 7:
            from aiops.base_schema import load_ids
            from aiops.checks_bot import _ensure_bot, send_and_wait, stop_bot

            page.goto(urls["messenger"], wait_until="domcontentloaded", timeout=45000)
            time.sleep(4.0)
            blk = _detect_lark_block(page)
            if blk:
                page.close()
                return blk, f"Lark Messenger chặn hoặc yêu cầu đăng nhập ({blk})"
            _inject_privacy_blur(page)
            grp = page.get_by_text("Mẫu Xanh – AI Ops").first
            if grp.count() > 0:
                grp.click()
                time.sleep(2.5)
            chat_id = load_ids()["chat"]["chat_id"]
            bot_proc = _ensure_bot()
            for cmd in ("/tonkho SP003", "/muahang", "/nhapkho PO-202611-031"):
                _, m, replies = send_and_wait(chat_id, cmd, 30)
                for r in replies:
                    if r.get("message_id"):
                        bot_msg_ids.append(r["message_id"])
                time.sleep(5.5)
            _save_video(page, dest)
            recalled = _recall_bot_messages(bot_msg_ids)
            if bot_proc:
                stop_bot(bot_proc)
            return "OK", f"OK ({'headless' if headless else 'headed'}, recalled={recalled}) -> {dest.name}"

        if sid == 8:
            page.goto(urls["approval"], wait_until="domcontentloaded", timeout=45000)
            time.sleep(4.5)
            blk = _detect_lark_block(page)
            if blk:
                page.close()
                return blk, f"Lark Approval chặn hoặc yêu cầu đăng nhập ({blk})"
            _inject_privacy_blur(page)
            # Cố gắng mở phiếu mẫu hoặc giữ màn hình Approval
            for needle in ("PO-202612-036", "0080005", "Mẫu Xanh"):
                loc = page.get_by_text(needle).first
                if loc.count() > 0:
                    loc.click()
                    time.sleep(4.5)
            if metrics.get("b7_pass"):
                page.goto(urls["don_mua_hang"], wait_until="domcontentloaded", timeout=45000)
                time.sleep(3.5)
                _inject_privacy_blur(page)
                time.sleep(4.5)
            else:
                time.sleep(6.0)
            _save_video(page, dest)
            return "OK", f"OK ({'headless' if headless else 'headed'}, b7_pass={metrics.get('b7_pass')}) -> {dest.name}"

        return "ERR", f"Unknown Lark scene {sid}"
    except Exception as e:
        return "ERR", f"{type(e).__name__}: {str(e)[:200]}"
    finally:
        if bot_proc:
            try:
                from aiops.checks_bot import stop_bot
                stop_bot(bot_proc)
            except Exception:
                pass
        ctx.close()


def _record_lark_scene(pw, sid: int, metrics: dict) -> tuple[bool, str]:
    if not (PROFILE_DIR / ".lark_logged_in").exists():
        return False, f"CẦN ĐĂNG NHẬP: hãy chạy `.venv\\Scripts\\python scripts\\video\\record_demo.py --login` 1 lần trước khi quay cảnh {sid}."
    st, msg = _record_lark_scene_attempt(pw, sid, metrics, headless=True)
    if st == "OK":
        return True, msg
    if st == "BLOCKED_CAPTCHA":
        return False, f"DỪNG ({st}): gặp CAPTCHA ở cảnh {sid}, vui lòng quay tay."
    # Thử fallback có giao diện (cửa sổ nhỏ) nếu headless bị Lark Web chặn
    print(f"  [Scene {sid}] Headless không vào được ({st}), thử lại với Playwright có giao diện...", flush=True)
    st2, msg2 = _record_lark_scene_attempt(pw, sid, metrics, headless=False)
    if st2 == "OK":
        return True, msg2
    return False, f"DỪNG ({st2}): {msg2}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--login", action="store_true", help="Mở Playwright có giao diện để đăng nhập Lark Web 1 lần")
    ap.add_argument("--scene", type=int, help="Quay riêng cảnh N (1..12)")
    ap.add_argument("--local-only", action="store_true", help="Chỉ quay các cảnh offline không cần Lark Web")
    args = ap.parse_args()

    if args.login:
        return run_login()

    metrics = collect_live_metrics(run_pytest=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    # Lưu metrics không chứa dữ liệu nhạy cảm
    METRICS_PATH.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    if metrics["readme_diffs"]:
        print("CẢNH BÁO — Số liệu khác README.md:", metrics["readme_diffs"], flush=True)

    html_paths = write_all_html(metrics, HTML_DIR)

    if args.scene:
        if args.scene == 2:
            s7 = RAW_DIR / "scene_07.webm"
            print(f"Cảnh 2 cắt từ scene_07.webm (tồn tại={s7.exists()})", flush=True)
            return 0 if s7.exists() else 1
        targets = [args.scene]
    elif args.local_only:
        targets = LOCAL_SCENES
    else:
        targets = ALL_RECORD_SCENES

    log_data = json.loads(LOG_PATH.read_text(encoding="utf-8")) if LOG_PATH.exists() else {}
    all_ok = True
    with sync_playwright() as pw:
        for sid in targets:
            print(f"Quay cảnh {sid:02d}...", flush=True)
            if sid in LOCAL_SCENES:
                ok, detail = _record_local_scene(pw, sid, html_paths)
            elif sid in LARK_SCENES:
                ok, detail = _record_lark_scene(pw, sid, metrics)
            else:
                ok, detail = False, f"Số cảnh không hợp lệ: {sid}"
            log_data[f"scene_{sid:02d}"] = {"ok": ok, "detail": detail}
            print(f"  -> {'PASS' if ok else 'FAIL'} scene_{sid:02d}: {detail}", flush=True)
            if not ok:
                all_ok = False
                if sid in LARK_SCENES and "DỪNG" in detail:
                    print("  ! Dừng quay cảnh Lark Web theo quy tắc an toàn.", flush=True)
                    break

    LOG_PATH.write_text(json.dumps(log_data, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
