"""Patran 自动建模 + 每步截图。

用法（在 PowerShell 里，先打开 Patran 2018，不要打开任何数据库）：
    python run_patran.py params\\tee_算例1_R50.json             # 建模并截图
    python run_patran.py params\\tee_算例1_R50.json --generate  # 只生成 .ses，不动 Patran
    python run_patran.py params\\xxx.json --from 05 --to 09     # 只跑其中几步
    python run_patran.py --calibrate                           # 重新标定命令输入框位置
"""

import argparse
import importlib
import json
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

DEFAULT_CONFIG = {
    "patran_home": "C:/MSC.Software/Patran_x64/20180",
    "patran_exe": "C:/MSC.Software/Patran_x64/20180/bin/patran.exe",
    "work_root": "C:/PatranWork",
    "output_root": "输出",
    "play_command": 'sf_play( "{ses}" )',
    "marker_command": 'utl_process_spawn( "cmd /c type nul > {flag}", FALSE )',
    "views": {
        "iso": ["ga_view_aa_set( 25., -35., 0. )", "gu_fit_view(  )"],
        "top": ["ga_view_aa_set( 90., 0., 0. )", "gu_fit_view(  )"],
    },
    "settle_seconds": 2.0,
    "default_timeout": 120,
}


def load_config():
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    for name in ("config.json", "config.local.json"):
        f = HERE / name
        if f.exists():
            cfg.update(json.loads(f.read_text(encoding="utf-8")))
    return cfg


def save_local(key, value):
    f = HERE / "config.local.json"
    d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    d[key] = value
    f.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def fwd(p):
    """PCL 字符串里统一用正斜杠，避免反斜杠被当成转义。"""
    return str(p).replace("\\", "/")


def safe_name(name):
    """步骤名里的 / \\ : 等不能出现在文件名里（如“生成1/4实体”），换成全角。"""
    table = str.maketrans({"/": "／", "\\": "＼", ":": "：", "*": "＊", "?": "？",
                           '"': "＂", "<": "＜", ">": "＞", "|": "｜"})
    return name.translate(table)


def winpath(p):
    """Windows 原生反斜杠路径（Patran 文件名解析只认这个）。"""
    return str(p).replace("/", "\\")


# ---------------- 生成 .ses ----------------

def generate(job_file, cfg):
    spec = json.loads(Path(job_file).read_text(encoding="utf-8"))
    job = spec["job"]
    if not job.isascii() or " " in job:
        sys.exit(f"job 名只能用英文、数字、下划线（Patran 不认中文路径）：{job}")
    model = importlib.import_module(f"models.{spec['model']}")
    p = model.defaults(spec["params"])
    errs = model.validate(p)
    if errs:
        sys.exit("参数不满足要求：\n  - " + "\n  - ".join(errs))

    work = Path(cfg["work_root"]) / job
    if not str(work).isascii() or " " in str(work):
        sys.exit(f"work_root 必须是纯英文且不含空格的路径：{work}")
    out = HERE / cfg["output_root"] / job
    (work / "flags").mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)

    # 新建数据库、改工作目录这几条用 Windows 原生反斜杠路径（和 Patran 自己录的 .jou 一致），
    # 正斜杠路径在文件名解析上实测出过问题。
    subst = {
        "{TEMPLATE}": winpath(Path(cfg["patran_home"]) / "template.db"),
        "{DB}": winpath(work / f"{job}.db"),
        "{WORKDIR}": winpath(work),
    }
    steps, all_lines = [], []
    for key, name, body, view, timeout in model.steps(p):
        for k, v in subst.items():
            body = body.replace(k, v)
        view_lines = cfg["views"].get(view, []) if view else []
        flag = work / "flags" / f"step{key}.done"
        ses = work / f"step{key}.ses"
        text = [f"$# Step {key}  ({job})", body, *view_lines,
                cfg["marker_command"].replace("{flag}", fwd(flag)), ""]
        ses.write_text("\n".join(text), encoding="ascii")
        all_lines += [f"$# ===== Step {key} =====", body, *view_lines]
        steps.append(dict(key=key, name=name, ses=ses, flag=flag, shoot=view is not None,
                          timeout=timeout or cfg["default_timeout"]))
    (work / "all_steps.ses").write_text("\n".join(all_lines) + "\n", encoding="ascii")

    info = [f"{model.TITLE}  —  {job}", "", "参数："]
    info += [f"  {k} = {p[k]}    # {model.PARAMS.get(k, '')}" for k in p]
    info += ["", "派生量："] + [f"  {k}: {v}" for k, v in model.derived(p).items()]
    (out / "参数与派生量.txt").write_text("\n".join(info) + "\n", encoding="utf-8")
    print("\n".join(info))
    print(f"\n已生成 {len(steps)} 步脚本：{work}")
    print(f"  完整脚本（可在 Patran 里 File > Session > Play 手动跑）：{work / 'all_steps.ses'}")
    return job, work, out, steps


# ---------------- 跑 Patran ----------------

def get_window(cfg, wc):
    hwnd, title = wc.find_patran_window()
    if hwnd:
        return hwnd
    exe = Path(cfg["patran_exe"])
    if exe.exists():
        import subprocess
        print(f"没找到 Patran 窗口，正在启动：{exe}")
        subprocess.Popen([str(exe)], cwd=str(Path(cfg["work_root"])))
        for _ in range(180):
            time.sleep(1)
            hwnd, title = wc.find_patran_window()
            if hwnd:
                break
    if not hwnd:
        sys.exit("找不到 Patran 窗口。请先手动打开 Patran 2018，再运行本脚本。")
    input("Patran 已打开。等它完全启动（许可证弹窗都关掉）后按回车继续...")
    return hwnd


def calibrate(cfg, wc):
    hwnd = get_window(cfg, wc)
    wc.bring_to_front(hwnd)
    wc.maximize(hwnd)
    print("\n请把鼠标移到 Patran 窗口最下方【命令输入框】（能输入命令的那一行）上，")
    print("保持不动，5 秒后记录位置……")
    for i in range(5, 0, -1):
        print(f"  {i}", end="", flush=True)
        time.sleep(1)
    x, y = wc.cursor_pos()
    l, t, r, b = wc.window_rect(hwnd)
    entry = {"dx": x - l, "dy_from_bottom": b - y}
    save_local("command_entry", entry)
    cfg["command_entry"] = entry
    print(f"\n已记录：距窗口左边 {entry['dx']} 像素、距底边 {entry['dy_from_bottom']} 像素（存在 config.local.json）")
    return entry


def entry_xy(cfg, wc, hwnd):
    e = cfg["command_entry"]
    l, t, r, b = wc.window_rect(hwnd)
    return l + e["dx"], b - e["dy_from_bottom"]


def run(job, work, out, steps, cfg, first, last):
    import winctl as wc
    wc.set_dpi_aware()
    hwnd = get_window(cfg, wc)
    if "command_entry" not in cfg:
        calibrate(cfg, wc)

    db = work / f"{job}.db"
    if first <= "00" and db.exists():
        bak = work / f"{job}_{datetime.now():%m%d_%H%M%S}.bak"
        db.rename(bak)
        print(f"旧数据库已改名为 {bak.name}")
        jou = work / f"{job}.db.jou"
        if jou.exists():
            jou.rename(work / f"{bak.stem}.db.jou")
    if first <= "00":
        input("确认 Patran 里【没有打开任何数据库】（刚启动的空白状态），按回车开始...")

    log = [f"{datetime.now():%Y-%m-%d %H:%M:%S}  {job}"]
    for s in steps:
        if not (first <= s["key"] <= last):
            continue
        s["flag"].unlink(missing_ok=True)
        print(f"\n[{s['key']}] {s['name']} ...", end="", flush=True)
        wc.bring_to_front(hwnd)
        wc.maximize(hwnd)
        t0 = time.time()
        wc.type_command(entry_xy(cfg, wc, hwnd), cfg["play_command"].replace("{ses}", fwd(s["ses"])), hwnd)
        l, t, r, b = wc.window_rect(hwnd)
        wc.move(r - 5, (t + b) // 2)  # 鼠标挪开，避免提示框挡住

        while not s["flag"].exists() and time.time() - t0 < s["timeout"]:
            time.sleep(0.3)
        dt = time.time() - t0
        if not s["flag"].exists():
            print(f" 超过 {s['timeout']} 秒没完成。")
            print("  可能弹出了对话框或命令报错：去 Patran 里看一眼、处理掉。")
            ans = input("  处理完按回车截图继续；输入 s 不截图继续；输入 q 退出：").strip().lower()
            if ans == "q":
                break
            if ans == "s":
                log.append(f"[{s['key']}] {s['name']}  超时，未截图")
                continue
            wc.bring_to_front(hwnd)
        else:
            print(f" 完成（{dt:.1f} 秒）", end="")
        if s["shoot"]:
            time.sleep(cfg["settle_seconds"])
            for t in wc.minimize_topmost_over(hwnd):
                print(f"（已把挡住 Patran 的窗口“{t}”最小化）", end="")
            if not wc.is_foreground(hwnd):
                wc.bring_to_front(hwnd)
                time.sleep(0.5)
            png = out / safe_name(f"{s['key']}_{s['name']}.png")
            size = wc.capture(hwnd, png)
            print(f"，截图 {png.name} {size[0]}x{size[1]}", end="")
        log.append(f"[{s['key']}] {s['name']}  {dt:.1f}s")

    print("\n")
    log += ["", *summary(work / f"{job}.db.jou")]
    for f in (db, work / f"{job}.db.jou"):
        try:
            if f.exists():
                shutil.copy2(f, out / f.name)
        except OSError as e:
            log.append(f"复制 {f.name} 失败（Patran 可能占用着，关掉 Patran 后手动复制）：{e}")
    (out / "运行记录.txt").write_text("\n".join(log) + "\n", encoding="utf-8")
    print("\n".join(log[-6:]))
    print(f"\n全部完成。截图和运行记录在：{out}")
    print(f"要交的数据库以 {db} 为准（关掉 Patran 后再复制最稳妥）。")


def summary(jou):
    """从 .db.jou 里摘出报告要用的数字。"""
    import re
    if not jou.exists():
        return ["（没找到 .db.jou，统计数字请看 Patran 命令窗口）"]
    text = jou.read_text(encoding="gbk", errors="ignore")
    res = []
    for pat, label in [(r"=== (\d+) nodes created", "节点数"),
                       (r"=== (\d+) elements created", "单元数"),
                       (r"(\d+) nodes deleted", "合并掉的重合节点")]:
        m = re.findall(pat, text)
        if m:
            res.append(f"{label}：{m[-1]}")
    res.append("Jacobian Ratio 最大值：见 15 号截图里的色带最大值")
    return res


def main():
    ap = argparse.ArgumentParser(description="Patran 自动建模 + 每步截图")
    ap.add_argument("job", nargs="?", help="参数文件，如 params\\tee_算例1_R50.json")
    ap.add_argument("--generate", action="store_true", help="只生成 .ses，不操作 Patran")
    ap.add_argument("--calibrate", action="store_true", help="重新标定 Patran 命令输入框位置")
    ap.add_argument("--from", dest="first", default="00", help="从第几步开始，如 05")
    ap.add_argument("--to", dest="last", default="99", help="到第几步结束")
    a = ap.parse_args()
    cfg = load_config()

    if a.calibrate:
        import winctl as wc
        wc.set_dpi_aware()
        calibrate(cfg, wc)
        if not a.job:
            return
    if not a.job:
        ap.print_help()
        return
    job, work, out, steps = generate(a.job, cfg)
    if not a.generate:
        run(job, work, out, steps, cfg, a.first.zfill(2), a.last.zfill(2))


if __name__ == "__main__":
    main()
