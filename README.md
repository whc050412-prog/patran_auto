# patran_auto：Patran 自动建模 + 自动截图

改一个参数文件，脚本就会在 **MSC Patran 2018** 里从新建数据库开始，一步步建好模型、划好网格，并给每一步截一张**整窗口图**（这一步的命令和参数显示在下方命令窗口里），按 `步骤号_步骤名.png` 保存。适合有限元课程实验报告这类"每个关键步骤都要截图"的场合。

目前内置一种结构：**不等圆柱贯穿结构（T 型管）的 Hex8 全六面体网格**（钱币原理分区，建 1/4 再镜像），共 17 步：

建大圆柱曲面 → 小圆柱顶圆 → 底平面分块 → 曲面打断 → 钱币原理分区线 → 分区面 → 镜像 → 投影 → 建实体 → 镜像成完整模型 → 划 Hex8 网格 → 节点合并 → 自由面检查 → Jacobian 检查 → 保存

> **说明：** 本工具仅供学习参考。用在课程作业上之前，请先确认你们课程是否允许。

## 运行环境

- Windows 10/11
- MSC Patran 2018（其他版本未测试）
- Python 3.9 及以上，外加 Pillow：
  ```powershell
  pip install -r requirements.txt
  ```

整个工具只用 Python 和 Windows 自带的接口控制鼠标键盘、截图，**不需要任何 AI 工具**。

## 快速开始

1. 打开 Patran 2018，**不要打开任何数据库**，停在刚启动的空白界面。
2. 在 PowerShell 里进入本文件夹，运行参考算例 1：
   ```powershell
   python run_patran.py params\tee_算例1_R50.json
   ```
3. 第一次运行会让你**标定命令输入框**：把鼠标移到 Patran 窗口最下面那一行能输命令的输入框上，不动，等 5 秒。位置会存进 `config.local.json`，以后不用再标。
4. 之后脚本会自动一步步执行、截图。**运行期间不要动鼠标键盘**（脚本靠模拟点击和粘贴工作，还会覆盖你的剪贴板）。

**先用算例 1 验证环境。** 正确结果是：129096 个节点、102400 个单元、合并掉 19816 个节点、Jacobian 最大值约 4.03（在 `输出\tee_v1\运行记录.txt` 和 15 号截图里）。对上了，就说明在你的电脑上能正常工作。

## 换成自己的参数

复制一份 `params\tee_算例2_R60.json`，改里面的数和 `job` 名（`job` 只能用英文、数字、下划线），然后运行：

```powershell
python run_patran.py params\你的文件.json
```

参数不合理时（比如小圆柱太粗，伸出了所在的分块），脚本会直接告诉你哪一条不满足，不会去动 Patran。

| 参数 | 含义 |
|---|---|
| R, L | 大圆柱半径、长度（轴线沿 Z，z 从 −L/2 到 L/2，取 y ≥ 0 的上半圆柱面） |
| y_base | 底座底面 y 坐标（< 0） |
| r, y_top | 小圆柱半径（轴线沿 Y）、顶面 y 坐标（> R） |
| a | 钱币原理中心方块半边长（可省略，默认 r/2） |
| h | 网格尺寸 Global Edge Length |
| tol | 几何容差（默认 0.05） |

**限制：** 为了换参数后每一步的对象编号都不变，分块线固定在 x = ±R/2、z = ±L/4，所以小圆柱半径 r 必须小于 0.9 × min(R/2, L/4)。

参考算例 2（R60、L120、r20、y_top 100、y_base −30、a 10、h 3）的正确结果：138028 节点、109760 单元、合并 21141 个节点、Jacobian 最大 3.51。

## 结果在哪

| 内容 | 位置 |
|---|---|
| 截图、`参数与派生量.txt`、`运行记录.txt`（节点数、单元数等） | `输出\<job名>\` |
| Patran 数据库 `.db` 和每一步的脚本 `.ses` | `C:\PatranWork\<job名>\` |

Patran 不认中文路径，所以数据库放在 `C:\PatranWork`（可在 `config.json` 的 `work_root` 修改，必须是纯英文、无空格的路径）。要交的 `.db` 以 `C:\PatranWork\<job名>\` 里的为准，关掉 Patran 后再复制最稳妥。

## 其他用法

```powershell
python run_patran.py params\xxx.json --generate          # 只生成脚本，不动 Patran
python run_patran.py params\xxx.json --from 05 --to 09   # 只跑其中几步
python run_patran.py --calibrate                         # 窗口布局变了，重新标定输入框
```

`C:\PatranWork\<job名>\all_steps.ses` 是整套命令，也可以在 Patran 里用 File → Session → Play 手动播放（不截图）。

## 配置（config.json）

| 键 | 作用 |
|---|---|
| `patran_home` / `patran_exe` | Patran 安装位置。装在别处时改这两项 |
| `work_root` | 数据库存放目录（纯英文路径） |
| `output_root` | 截图输出目录 |
| `views` | 截图前设置视角的命令 |
| `settle_seconds` | 每步完成后等多久再截图 |

## 遇到问题

- **某一步等太久：** 脚本会停下来问你。去 Patran 看一眼，有弹窗就点掉，然后回到 PowerShell 按回车继续。
- **提示"Patran 没能切到最前面"：** 用鼠标点一下 Patran 窗口，再重新运行。
- **截图里有别的窗口：** 脚本会自动最小化挡在 Patran 上面的"总在最前"窗口，其他窗口请运行前自己关掉或最小化。
- **重跑：** 从 00 步开始时，Patran 里不能有打开的数据库（File → Close）；同名旧数据库会被自动改名为 `.bak` 备份。
- 报错信息看 Patran 命令窗口里的红字。

## 加新的结构

每种结构是 `models\` 下的一个 Python 文件。做法是：先在 Patran 里手动做一遍，拿到 Patran 自动录下的 `xxx.db.jou`，再照着它把命令写成参数化的步骤。具体步骤和已知的坑写在 [CLAUDE.md](CLAUDE.md) 里。这份文件是写给 AI 编程助手看的（Claude Code 会自动读取，用其他工具时把它发给对方即可），人看也一样适用。

## 文件结构

```
run_patran.py   执行器：读参数 → 生成每步 .ses → 在 Patran 里播放 → 截图
winctl.py       找窗口、点击、粘贴、截图（ctypes + Pillow）
pcl.py          拼 PCL 命令的格式工具
models/tee.py   不等圆柱贯穿结构
params/         参数文件
config.json     路径和运行设置
```

## 许可证

[MIT](LICENSE)。MSC Patran 是 MSC Software / Hexagon 的商业软件，本项目不包含它的任何文件，与其官方无关。
