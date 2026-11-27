"""生成 Patran PCL 会话命令的小工具（格式照 Patran 2018 自己录的 .jou）。"""

import math


def num(x):
    """数字 -> PCL 写法：去掉多余的 0，-0 写成 0。"""
    x = float(x)
    if abs(x) < 1e-12:
        x = 0.0
    s = f"{x:.6f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def real(x):
    """REAL 参数，写成 90. / 0.5 这种带小数点的形式。"""
    s = num(x)
    return s if "." in s else s + "."


def pt(x, y, z):
    return f'"[{num(x)} {num(y)} {num(z)}]"'


def vec(x, y, z):
    return f'"<{num(x)} {num(y)} {num(z)}>"'


def q(s):
    return f'"{s}"'


def call(name, *args, width=78):
    """拼一条函数调用；超长时按 Patran 的习惯在参数之间用 ' @' 续行。"""
    head = f"{name}( "
    if not args:
        return f"{name}(  )"
    lines, cur = [], head
    for i, a in enumerate(args):
        piece = a + (", " if i < len(args) - 1 else " )")
        if len(cur) + len(piece) > width and cur.strip() and cur != head:
            lines.append(cur.rstrip() + " @")
            cur = piece
        else:
            cur += piece
    lines.append(cur)
    return "\n".join(lines)


def deg_xz(r, ang_deg, y):
    """在 y 平面上半径 r、从 +X 往 -Z 转 ang_deg 度的点。"""
    a = math.radians(ang_deg)
    return (r * math.cos(a), y, -r * math.sin(a))
