"""Bước C — Dựng video demo bằng FFmpeg từ các cảnh trong .tmp_video/raw/.

Đầu ra trong .tmp_video/out/:
  - demo_mua_hang_kho.mp4 (H.264, 1920x1080, <= 25 MB, -movflags +faststart, nhãn cố định + phụ đề burn-in)
  - demo_mua_hang_kho.vtt (phụ đề WebVTT tiếng Việt, số liệu đọc động từ metrics.json)
  - demo_mua_hang_kho_poster.jpg (1280x720)
Ngoài ra trích 1 frame mỗi 5 giây vào .tmp_video/frames/ để tự kiểm tra trước khi duyệt.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TMP_VIDEO = ROOT / ".tmp_video"
RAW_DIR = TMP_VIDEO / "raw"
OUT_DIR = TMP_VIDEO / "out"
FRAMES_DIR = TMP_VIDEO / "frames"

# (scene_id, target_duration_sec, is_lark_scene)
TIMELINE = [
    (1, 5.0, False),
    (2, 5.0, True),   # Cắt từ scene_07.webm
    (3, 15.0, False),
    (4, 10.0, False),
    (5, 15.0, False),
    (6, 25.0, True),
    (7, 25.0, True),
    (8, 20.0, True),
    (9, 15.0, False),
    (10, 20.0, False),
    (11, 10.0, False),
    (12, 5.0, False),
]  # Tổng = 170s (với xfade 0.25s * 11 = 2.75s -> ~167.25s, nằm gọn trong 165-180s)

XFADE_SEC = 0.25
MAX_BYTES = 25 * 1024 * 1024


def _ffprobe_duration(path: Path) -> float:
    p = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(p.stdout.strip())


def _fmt_ts_vtt(sec: float) -> str:
    ms = int(round(sec * 1000))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def _fmt_ts_ass(sec: float) -> str:
    cs = int(round(sec * 100))
    h, rem = divmod(cs, 360000)
    m, rem = divmod(rem, 6000)
    s, cs = divmod(rem, 100)
    return f"{h:d}:{m:02d}:{s:02d}.{cs:02d}"


def build_subtitles(m: dict) -> list[tuple[int, str, str]]:
    """Sinh phụ đề <= 2 dòng từ số liệu thật đọc lúc quay."""
    d_fmt = "/".join(reversed(m["ngay_chay"].split("-")[:3])) if "-" in m["ngay_chay"] else m["ngay_chay"]
    return [
        (1, "Chào bạn, tôi là Nam Phương — Business Analyst.",
         "Đây là demo phân hệ Mua hàng – Kho tôi xây dựng cùng AI trên Lark."),
        (2, "Chỉ một lệnh trong nhóm chat, tồn kho và đề xuất đặt hàng hiện ra ngay.",
         "Hãy xem tôi đã phân tích, xây dựng và kiểm thử hệ thống này như thế nào."),
        (3, "Trước đây mua hàng, kho và kế toán dùng Excel và Zalo rời rạc.",
         "Tôi vẽ BPMN 5 swimlane để chuẩn hóa điểm số hóa và tự động hóa."),
        (4, f"{m['so_us']} User Story theo chuẩn Given/When/Then được viết rõ tiêu chí nghiệm thu.",
         "Ma trận truy vết nối thẳng từ quy tắc nghiệp vụ đến từng test case."),
        (5, "BA viết đặc tả, Claude Code xây dựng, rồi BA review phát hiện điểm lệch.",
         f"Qua {m['so_giai_doan']} giai đoạn duyệt và {m['so_diem_review']} điểm rà soát, toàn bộ lỗi đều được sửa và kiểm chứng."),
        (6, f"Lark Base mở rộng thành {m['tong_bang']} bảng, {m['tong_view']} view và dashboard {m['so_khoi_dash']} khối.",
         "Tồn kho tính tổng động từ thẻ kho theo SKU, không lưu tồn trùng lặp."),
        (7, f"Nhân viên kho và mua hàng tra cứu ngay trên nhóm chat qua {m['so_lenh_moi']} lệnh mới.",
         "Bot trả thẻ tồn kho, gợi ý đặt hàng 28 ngày và tiến độ nhận PO."),
        (8, "Đơn từ 20 triệu và hóa đơn lệch đi qua luồng duyệt riêng kèm tóm tắt AI.",
         m["phu_de_trang_thai_b7"]),
        (9, "Phép tính lệch số lượng và biên dung sai giá đúng ±2,00% chạy bằng code thuần.",
         f"Vượt ngưỡng là tách ngay Lệch giá và nhờ AI giải thích với {m['ai_po_pass']}/{m['ai_po_total']} ca đạt."),
        (10, f"Chạy trực tiếp pytest đạt toàn bộ {m['pytest_passed']} unit test logic thuần.",
         f"Phát lại kết quả {d_fmt}: {m['verify_pass']}/{m['verify_total']} kiểm tra Lark thật và E2E {m['e2e_pass']}/{m['e2e_total']} bước đạt."),
        (11, f"Dữ liệu tồn đầu kỳ Excel bẩn được làm sạch còn {m['clean_valid']}/{m['clean_total']} dòng hợp lệ trước go-live.",
         f"Hệ thống sẵn sàng checklist vận hành, hypercare 2 tuần và {m['so_kpi']} KPI đo lường."),
        (12, "Toàn bộ mã nguồn, tài liệu BA và báo cáo kiểm thử đều công khai trên GitHub.",
         "Cảm ơn anh chị đã theo dõi phần trình bày dự án Mẫu Xanh."),
    ]


def write_vtt_and_ass(subs: list[tuple[int, str, str]], out_vtt: Path, out_ass: Path) -> None:
    dur_map = {sid: dur for sid, dur, _ in TIMELINE}
    vtt_lines = ["WEBVTT", ""]
    ass_lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1920",
        "PlayResY: 1080",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Default,Segoe UI,42,&H00FFFFFF,&H000000FF,&H000B1220,&HB4080E1A,-1,0,0,0,100,100,0,0,3,2.5,0,2,80,80,34,1",
        "Style: Badge,Segoe UI,28,&H00FDE68A,&H000000FF,&H000B1220,&HC80F172A,-1,0,0,0,100,100,0,0,3,2,0,9,36,36,24,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    t = 0.0
    for idx, (sid, l1, l2) in enumerate(subs):
        d = dur_map[sid]
        end = t + d - (XFADE_SEC if idx < len(subs) - 1 else 0.0)
        start_show = t + 0.15
        end_show = max(start_show + 1.0, end - 0.1)
        vtt_lines.append(f"{idx + 1}")
        vtt_lines.append(f"{_fmt_ts_vtt(start_show)} --> {_fmt_ts_vtt(end_show)}")
        vtt_lines.append(l1)
        vtt_lines.append(l2)
        vtt_lines.append("")

        ass_txt = f"{l1}\\N{l2}"
        ass_lines.append(f"Dialogue: 0,{_fmt_ts_ass(start_show)},{_fmt_ts_ass(end_show)},Default,,0,0,0,,{ass_txt}")
        t = end

    # Nhãn cố định góc trên phải suốt video
    ass_lines.append(f"Dialogue: 1,0:00:00.00,{_fmt_ts_ass(t)},Badge,,0,0,0,,Dữ liệu giả lập – Mẫu Xanh")
    out_vtt.write_text("\n".join(vtt_lines), encoding="utf-8")
    out_ass.write_text("\n".join(ass_lines), encoding="utf-8")


def _find_raw(sid: int) -> Path:
    for ext in (".webm", ".mp4", ".mkv"):
        p = RAW_DIR / f"scene_{sid:02d}{ext}"
        if p.exists():
            return p
    raise FileNotFoundError(f"Thiếu clip thô cho scene_{sid:02d} trong {RAW_DIR}")


def _prepare_clip(sid: int, target_dur: float, is_lark: bool, work_dir: Path) -> Path:
    """Chuẩn hóa từng cảnh về 1920x1080 30fps, tăng tốc/cắt đúng thời lượng mục tiêu & blur vùng nhạy cảm."""
    out = work_dir / f"prep_{sid:02d}.mp4"
    if sid == 2:
        # Cắt 5s hook từ scene_07 (đoạn có thẻ /tonkho đầu tiên)
        src = _find_raw(7)
        raw_dur = _ffprobe_duration(src)
        ss = min(max(0.0, raw_dur * 0.28), max(0.0, raw_dur - target_dur - 0.5))
        cmd = [
            "ffmpeg", "-y", "-ss", f"{ss:.2f}", "-t", f"{target_dur:.2f}", "-i", str(src),
            "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p,"
                   "split[base][top];[top]crop=420:76:1500:0,boxblur=16:2[b1];[base][b1]overlay=1500:0",
            "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "20", str(out),
        ]
        subprocess.run(cmd, check=True)
        return out

    src = _find_raw(sid)
    raw_dur = _ffprobe_duration(src)
    pts_ratio = target_dur / max(raw_dur, 0.5)
    vf_parts = [
        f"setpts={pts_ratio:.6f}*PTS",
        "fps=30",
        "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2",
        "format=yuv420p",
    ]
    vf = ",".join(vf_parts)
    if is_lark:
        # Che bổ sung vùng góc trên phải (avatar/user) và góc trên trái (tenant header)
        vf = (
            f"{vf},split=3[main][top_r][top_l];"
            "[top_r]crop=420:76:1500:0,boxblur=16:2[br];"
            "[top_l]crop=340:56:0:0,boxblur=14:2[bl];"
            "[main][br]overlay=1500:0[m1];"
            "[m1][bl]overlay=0:0"
        )
    cmd = [
        "ffmpeg", "-y", "-i", str(src), "-t", f"{target_dur:.2f}",
        "-vf", vf, "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "20", str(out),
    ]
    subprocess.run(cmd, check=True)
    return out


def main() -> int:
    metrics_path = RAW_DIR / "metrics.json"
    if not metrics_path.exists():
        print("LOI: Chưa có .tmp_video/raw/metrics.json (chạy record_demo.py trước).", file=sys.stderr)
        return 1
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    if metrics.get("readme_diffs"):
        print("CẢNH BÁO — Số liệu khác README.md:", metrics["readme_diffs"], flush=True)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    work_dir = TMP_VIDEO / "work"
    work_dir.mkdir(parents=True, exist_ok=True)

    subs = build_subtitles(metrics)
    vtt_path = OUT_DIR / "demo_mua_hang_kho.vtt"
    ass_path = work_dir / "subtitles.ass"
    write_vtt_and_ass(subs, vtt_path, ass_path)

    clips = [_prepare_clip(sid, dur, is_lark, work_dir) for sid, dur, is_lark in TIMELINE]

    # Ghép xfade ngắn (0.25s) giữa 12 cảnh -> 167.25s
    merged_path = work_dir / "merged_no_sub.mp4"
    inputs = []
    for c in clips:
        inputs += ["-i", str(c)]
    filter_parts = []
    offset = 0.0
    prev_label = "[0:v]"
    for i in range(1, len(clips)):
        prev_dur = TIMELINE[i - 1][1]
        offset += prev_dur - XFADE_SEC
        out_label = f"[v{i}]" if i < len(clips) - 1 else "[vout]"
        filter_parts.append(
            f"{prev_label}[{i}:v]xfade=transition=fade:duration={XFADE_SEC}:offset={offset:.2f}{out_label}"
        )
        prev_label = out_label
    subprocess.run(
        ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filter_parts),
         "-map", "[vout]", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", str(merged_path)],
        check=True,
    )

    # Burn-in phụ đề + nhãn cố định góc phải, tối ưu dung lượng <= 25 MB, faststart
    out_mp4 = OUT_DIR / "demo_mua_hang_kho.mp4"
    ass_escaped = str(ass_path).replace("\\", "/").replace(":", "\\:")
    for crf in (23, 25, 27, 29):
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(merged_path), "-vf", f"ass='{ass_escaped}'",
             "-c:v", "libx264", "-preset", "slow", "-crf", str(crf), "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", str(out_mp4)],
            check=True,
        )
        if out_mp4.stat().st_size <= MAX_BYTES:
            break

    # Poster 1280x720 (lấy từ khung 2.5s cảnh 1 đã burn-in nhãn)
    poster_path = OUT_DIR / "demo_mua_hang_kho_poster.jpg"
    subprocess.run(
        ["ffmpeg", "-y", "-ss", "2.5", "-i", str(out_mp4), "-vframes", "1",
         "-vf", "scale=1280:720", "-q:v", "2", str(poster_path)],
        check=True,
    )

    # Trích 1 frame mỗi 5 giây để tự kiểm tra
    for old_f in FRAMES_DIR.glob("frame_*.jpg"):
        old_f.unlink()
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(out_mp4), "-vf", "fps=1/5,scale=960:540", "-q:v", "3",
         str(FRAMES_DIR / "frame_%03d.jpg")],
        check=True,
    )

    dur = _ffprobe_duration(out_mp4)
    size_mb = out_mp4.stat().st_size / (1024 * 1024)
    frames = sorted(FRAMES_DIR.glob("frame_*.jpg"))
    print(f"OUT_MP4: {out_mp4} | duration={dur:.2f}s | size={size_mb:.2f} MB | frames={len(frames)}", flush=True)
    print(f"OUT_VTT: {vtt_path}", flush=True)
    print(f"OUT_POSTER: {poster_path}", flush=True)
    if size_mb > 25.0:
        print("LOI: Dung lượng vượt 25 MB!", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
