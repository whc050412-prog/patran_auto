# patran_auto —— 给 AI 编程助手的说明

（Claude Code 会自动读这个文件；用其他 AI 编程工具时，把这个文件发给它即可。）

用途：在 **MSC Patran 2018**（Windows，默认装在 `C:\MSC.Software\Patran_x64\20180`）里按参数自动建模，
并给每个关键步骤截**整窗口图**（常用于有限元课程实验报告）。生成的 .db 要能在 Patran 2018 打开。

## 结构

| 文件 | 作用 |
|---|---|
| `run_patran.py` | 通用执行器：读参数 → 调模型生成每步 `stepNN.ses` → 在 Patran 命令行粘贴 `sf_play("...ses")` → 等标志文件出现 → 截整窗口图 |
| `winctl.py` | ctypes 实现的找窗口、点击、剪贴板粘贴（避开中文输入法）、截图（Pillow ImageGrab） |
| `pcl.py` | 拼 PCL 命令的格式工具（`call()` 按 Patran 习惯用 ` @` 续行） |
| `models/<name>.py` | 每种结构一个文件，需提供 `TITLE, PARAMS, defaults(p), validate(p), derived(p), steps(p)` |
| `params/*.json` | `{"model": "tee", "job": "英文名", "params": {...}}` |
| `config.json` / `config.local.json` | 路径、播放命令、视图命令、超时；local 里存标定的输入框位置 |

`steps(p)` 返回 `[(编号, 中文名, PCL文本, 视图名或None, 超时秒)]`。视图名为 None 的步骤不截图。
`{TEMPLATE} {DB} {WORKDIR}` 占位符由执行器替换。

## 写新模型的方法（新的结构）

1. 让用户先在 Patran 里手动做一遍（或已有做过的），拿到 `xxx.db.jou`（数据库同目录）。
2. **命令格式一律照 .jou 抄**，不要凭记忆写 PCL 函数签名。对象 ID 是命令的第一个参数（如 `"18"`），要写死成和 jou 一致。
   - jou 里紧跟在命令后的 `$? YES 38000219` 这类行是弹窗答案，要原样保留在同一位置。
   - 失败的尝试、`ga_view_*`、`$#` 注释、`ga_db_range_*`（报 Range not found 的）不要抄。
   - 新建数据库不要抄 jou 里的 `uil_file_rebuild.start`，用 `uil_file_new.go`（原因见下文）。
   - 参数里有一长串 `0.` 数组的函数（如 `ga_range_calculate_auto`），那些多半是输出参数，不能照抄常量。
3. 尺寸做成参数时，要保证换参数后**命令条数和对象编号不变**，否则后面引用的编号全错。
   做法：让分块位置与尺寸成比例（参见 `models/tee.py` 的 R/2、L/4），使打断比例等成为常数。
   做不到时在 `validate()` 里拦住，并说明原因。
4. 用手动建模时的那组参数生成后，和原 jou 逐条比对（去空白、合并续行后比较语句集合），只允许有意的差异。
5. 加一个 `params/<模型>_算例1_xxx.json`，跑通后把节点数、单元数等写进它的 `note`，作为别人验证环境的参考结果。

## 真机验证结果（2026-11-27，Patran 2018，Windows 11，2560x1600 屏）

`params/tee_算例1_R50.json`：129096 节点 / 102400 单元 / 合并 19816 / Jacobian 最大 4.03，与手动建模的数据库完全一致；
`params/tee_算例2_R60.json`：138028 / 109760 / 21141 / 3.51，全部 17 步无报错。已确认可用：

1. `sf_play( "{ses}" )`：命令逐条显示在命令窗口，`$?` 弹窗答案能自动应答。
2. `utl_process_spawn( "cmd /c type nul > {flag}", FALSE )`：标志文件正常生成（正斜杠路径）。
3. `ga_view_aa_set` + `gu_fit_view(  )` 视角合适。

真机上踩过的坑（已修好，别改回去）：
- **新建库不能用 jou 里的 `uil_file_rebuild.start`**：它从 File>New 表单取库名，命令行调用时库名为空，
  弹 "Journal file name .jou conflicts…" 并在 `bin` 目录下建出 `.db`。改用 `uil_file_new.go( 模板, 库 )`，
  库路径用反斜杠（`winpath()`）。
- jou 里的 `ga_range_calculate_auto(...)` 后几个参数是输出数组，照抄常量会报
  "Constant used where writable variable needed"，已删除，色带不受影响。
  → **抄 jou 时，凡是函数参数里有一长串 0. 数组的，多半是输出参数，不能照抄。**
- 步骤名里有 `/`（如"生成1/4实体"）会让截图路径变成子目录而崩溃，已用 `safe_name()` 转全角。
- 截图是按屏幕区域抓的，"总在最前"的窗口（Claude 桌面端悬浮窗等）会被截进去；
  截图前会自动最小化压在 Patran 上的 topmost 窗口（`winctl.minimize_topmost_over`）。
- **Claude Code 帮忙跑时不要用 computer-use 工具**：它操作期间屏幕四周会有一圈橙色光晕，会被截进图里，
  而且光晕从边缘渐变到很里面（菜单栏都被染色），裁剪去不掉。用 Bash 直接跑 `run_patran.py` 就没有。
  Patran 没开时，用 Bash `cmd //c start "" patran.exe` 启动，新启动的窗口能拿到前台。
- 后台进程不一定能把 Patran 切到前台（Claude 窗口在前时实测失败过，命令被粘进了 Claude 输入框）。
  现在 `type_command` 粘贴前会检查 Patran 是否在前台、输入框位置上是否是 Patran，不是就报错停下，不会乱粘。
- 输入框位置标定值存在 `config.local.json`（每台电脑不同，不进 git；2560x1600 屏、窗口最大化时约为 dx 737, dy_from_bottom 53）。

调试顺序：先 `--generate`；单步出问题用 `--from NN --to NN` 重跑（注意已执行过的步骤不要重复执行，会重复建对象）。

## 注意

- Patran 不认中文路径：工作目录 `work_root` 必须纯英文、无空格（默认 `C:/PatranWork`），`job` 名也只能用英文。截图输出目录可以是中文。
- 每次从 00 步开始前，Patran 里不能有已打开的数据库（00 步用 `uil_file_new.go` 新建）。
- 截图时鼠标键盘不能被用户占用；脚本用剪贴板粘贴命令，会覆盖用户剪贴板。
