"""不等圆柱贯穿结构：Hex8 全六面体网格（钱币原理分区，建 1/4 再镜像）。

命令和对象编号全部照一次手动建模成功时 Patran 录下的 .jou（2026-11-23）。
分区方式固定为：x 方向切在 ±R/2，z 方向切在 ±L/4。这样大圆柱曲面的
打断比例（0.5 / 0.667 / 0.333）与 R、L 无关，编号也永远不变，
只要满足 validate() 里的条件，换任何参数都能直接跑。
"""

import math

from pcl import call, num, pt, q, real, vec

TITLE = "不等圆柱贯穿结构的网格划分"

# 参数说明（也是 params/*.json 里的键）
PARAMS = {
    "R": "大圆柱半径（轴线沿 Z，取上半圆柱面）",
    "L": "大圆柱长度（z 从 -L/2 到 L/2）",
    "y_base": "底座底面的 y 坐标（< 0）",
    "r": "小圆柱半径（轴线沿 Y）",
    "y_top": "小圆柱顶面的 y 坐标（> R）",
    "a": "钱币原理中心方块的半边长（可省略，默认 r/2）",
    "h": "网格单元边长 Global Edge Length",
    "tol": "几何容差 Global Model Tolerance（默认 0.05）",
}


def defaults(p):
    p = dict(p)
    p.setdefault("a", p["r"] / 2)
    p.setdefault("tol", 0.05)
    return p


def validate(p):
    R, L, r, a = p["R"], p["L"], p["r"], p["a"]
    bx, bz = R / 2, L / 4
    errs = []
    if not r < 0.9 * min(bx, bz):
        errs.append(
            f"小圆柱半径 r={num(r)} 太大：必须小于 0.9×min(R/2, L/4) = {num(0.9 * min(bx, bz))}，"
            "否则小圆柱伸出了贯线所在的那一块，需要换一种分区方式。")
    if not a < 0.85 * r / math.sqrt(2):
        errs.append(f"方块半边长 a={num(a)} 太大：必须小于 {num(0.85 * r / math.sqrt(2))}（≈0.6r）。")
    if not p["y_top"] > R:
        errs.append(f"小圆柱顶面 y_top={num(p['y_top'])} 必须高于大圆柱顶部 R={num(R)}。")
    if not p["y_base"] < 0:
        errs.append(f"底座底面 y_base={num(p['y_base'])} 必须小于 0（大圆柱曲面两端在 y=0）。")
    if not p["h"] > 0:
        errs.append("网格尺寸 h 必须大于 0。")
    return errs


def derived(p):
    """报告里要用的派生量。"""
    R, L, r, a = p["R"], p["L"], p["r"], p["a"]
    m = r / math.sqrt(2)
    return {
        "x 方向分块线": f"x = ±{num(R / 2)}",
        "z 方向分块线": f"z = ±{num(L / 4)}",
        "45° 断点 M": f"({num(m)}, {num(p['y_top'])}, {num(-m)})",
        "方块角点 B": f"({num(a)}, {num(p['y_top'])}, {num(-a)})",
        "分割线下移距离": num(p["y_top"] - p["y_base"]),
    }


def steps(p):
    """返回 [(编号, 名称, PCL 文本, 视图, 超时秒)]。"""
    R, L, yb, r, yt, a, h, tol = (p[k] for k in ("R", "L", "y_base", "r", "y_top", "a", "h", "tol"))
    bx, bz = R / 2, L / 4
    m = r / math.sqrt(2)
    S = []

    def add(key, name, lines, view="iso", timeout=120):
        S.append((key, name, "\n".join(lines), view, timeout))

    # 00 新建数据库、改容差 —— 数据库路径由 run_patran.py 填进 {DB} / {TEMPLATE}
    add("00", "新建数据库并设置容差", [
        # 不能照 jou 用 uil_file_rebuild.start：它从 File>New 表单读库名，命令行调用时
        # 库名为空，会弹"Journal file name .jou conflicts"并把库建成 ".db"。（2026-11-27 实测）
        'uil_file_new.go( "{TEMPLATE}", "{DB}" )',
        'set_current_dir( "{WORKDIR}" )',
        call("pref_geo_set_v1", "0", "0.0099999998", "3"),
        call("pref_global_set_v3", "TRUE", "3", q(num(tol)), '"SAVE"'),
    ], view=None)

    add("01", "大圆柱曲面", [
        "STRING asm_create_line_arc_created_ids[VIRTUAL]",
        call("sgm_const_curve_arc3point", '"1"', "FALSE", pt(-R, 0, -L / 2), pt(0, R, -L / 2),
             pt(R, 0, -L / 2), "asm_create_line_arc_created_ids"),
        "STRING sgm_sweep_surface_e_created_ids[VIRTUAL]",
        call("sgm_const_surface_extrude", '"1"', vec(0, 0, L), "1.", "0.", '"[0 0 0]"', '"Coord 0"',
             '"Curve 1"', "sgm_sweep_surface_e_created_ids"),
    ])

    add("02", "小圆柱顶圆", [
        "STRING sgm_sweep_curve_rev_created_ids[VIRTUAL]",
        call("sgm_const_curve_revolve", '"2"', '"Coord 0.2"', "90.", "0.", '"Coord 0"', pt(r, yt, 0),
             "sgm_sweep_curve_rev_created_ids"),
        "STRING sgm_transform_curve_created_ids[VIRTUAL]",
        call("sgm_transform_rotate", '"3"', '"curve"', '"Coord 0.2"', "90.", "0.", '"Coord 0"', "3",
             "FALSE", '"Curve 2"', "sgm_transform_curve_created_ids"),
    ])

    add("03", "底平面分块", [
        "STRING asm_create_patch_xy_created_ids[VIRTUAL]",
        call("asm_const_patch_xyz", '"2"', vec(bx, 0, bz), pt(-R, yb, -L / 2), '"Coord 0"',
             "asm_create_patch_xy_created_ids"),
        "STRING sgm_transform_surf__created_ids[VIRTUAL]",
        call("sgm_transform_translate_v1", '"3"', '"surface"', vec(bx, 0, 0), real(bx), "FALSE",
             '"Coord 0"', "3", "FALSE", '"Surface 2"', "sgm_transform_surf__created_ids"),
        call("sgm_transform_translate_v1", '"6"', '"surface"', vec(0, 0, bz), real(bz), "FALSE",
             '"Coord 0"', "3", "FALSE", '"Surface 2 3 4 5"', "sgm_transform_surf__created_ids"),
    ])

    brk = ["STRING sgm_surface_break_p_created_ids[VIRTUAL]"]
    for sid, lst, direc, val in [
        ("18", "Surface 1", 2, "0.5"),            # z = 0
        ("20", "Surface 18 19", 2, "0.5"),        # z = ±L/4
        ("24", "Surface 20 21 22 23", 1, "0.5"),  # x = 0
        ("32", "Surface 24 26 28 30", 1, "0.667"),  # x = -R/2
        ("40", "Surface 25 27 29 31", 1, "0.333"),  # x = +R/2
    ]:
        brk.append(call("sgm_edit_surface_break_v1", q(sid), q(lst), "TRUE", "1", str(direc), val,
                        '""', '""', '""', "sgm_surface_break_p_created_ids"))
        brk.append("$? YES 38000219")
    add("04", "大圆柱曲面打断成4x4", brk)

    lines = [
        "STRING sgm_curve_break_poi_created_ids[VIRTUAL]",
        call("sgm_edit_curve_break_point", '"6"', pt(m, yt, -m), '"Curve 2"', "TRUE",
             "sgm_curve_break_poi_created_ids"),
        "$? YES 38000217",
        "STRING asm_line_2point_created_ids[VIRTUAL]",
    ]
    O, A, B, C = (0, yt, 0), (a, yt, 0), (a, yt, -a), (0, yt, -a)
    P1, P2, M = (r, yt, 0), (0, yt, -r), (m, yt, -m)
    for cid, s, e in [
        (8, O, A), (9, A, B), (10, B, C), (11, C, O),          # 中心方块
        (12, A, P1), (13, B, M), (14, C, P2),                  # 方块角 -> 圆弧
        (15, P1, (bx, yt, 0)), (16, M, (bx, yt, -bz)), (17, P2, (0, yt, -bz)),  # 辅助线 -> 块角
    ]:
        lines.append(call("asm_const_line_2point", q(cid), pt(*s), pt(*e), "0", '""', "50.", "1",
                          "asm_line_2point_created_ids"))
    lines.append("curve_label( TRUE )")
    add("05", "钱币原理分区线", lines, view="top")

    add("06", "顶面分区面", [
        "STRING sgm_surface_4edge_created_ids[VIRTUAL]",
        call("sgm_const_surface_4edge", '"48"', '"Curve 8"', '"Curve 9"', '"Curve 10"', '"Curve 11"',
             "sgm_surface_4edge_created_ids"),
        call("sgm_const_surface_4edge", '"49"', '"Curve 12"', '"Curve 6"', '"Curve 13"', '"Curve 9"',
             "sgm_surface_4edge_created_ids"),
        call("sgm_const_surface_4edge", '"50"', '"Curve 13"', '"Curve 7"', '"Curve 14"', '"Curve 10"',
             "sgm_surface_4edge_created_ids"),
    ], view="top")

    add("07", "镜像得到完整顶面", [
        "STRING sgm_transform_surf__created_ids[VIRTUAL]",
        call("sgm_transform_mirror", '"51"', '"surface"', '"Coord 0.1"', "0.", "TRUE", "FALSE",
             '"Surface 48 49 50"', "sgm_transform_surf__created_ids"),
        call("sgm_transform_mirror", '"54"', '"surface"', '"Coord 0.3"', "0.", "TRUE", "FALSE",
             '"Surface 48:53"', "sgm_transform_surf__created_ids"),
    ], view="top")

    add("08", "分割线移到底层和曲面层", [
        "STRING sgm_transform_curve_created_ids[VIRTUAL]",
        call("sgm_transform_translate_v1", '"18"', '"curve"', vec(0, yb - yt, 0), real(yt - yb), "FALSE",
             '"Coord 0"', "1", "FALSE", '"Curve 6 7 8:17"', "sgm_transform_curve_created_ids"),
        "STRING sgm_create_curve_pr_created_ids[VIRTUAL]",
        call("sgm_const_curve_project_v1", '"30"', '"Curve 6 7 8:17"', '"Surface 42"', "1", "FALSE", "3",
             '"<0 -1 0>"', '"Coord 0"', "0.0049999999", "sgm_create_curve_pr_created_ids"),
    ])

    e4 = ["STRING sgm_surface_4edge_created_ids[VIRTUAL]"]
    for sid, edges in [
        (60, ("Curve 32", "Curve 33", "Curve 34", "Curve 35")),
        (61, ("Curve 36", "Curve 30", "Curve 37", "Curve 33")),
        (62, ("Curve 37", "Curve 31", "Curve 38", "Curve 34")),
        (63, ("Curve 39", "Surface 42.3", "Curve 40", "Curve 30")),
        (64, ("Curve 40", "Surface 40.2", "Curve 41", "Curve 31")),
        (65, ("Curve 20", "Curve 21", "Curve 22", "Curve 23")),
        (66, ("Curve 24", "Curve 18", "Curve 25", "Curve 21")),
        (67, ("Curve 25", "Curve 19", "Curve 26", "Curve 22")),
        (68, ("Curve 27", "Surface 8.2", "Curve 28", "Curve 18")),
        (69, ("Curve 28", "Surface 4.3", "Curve 29", "Curve 19")),
    ]:
        e4.append(call("sgm_const_surface_4edge", q(sid), *[q(e) for e in edges],
                       "sgm_surface_4edge_created_ids"))
    add("09", "曲面层和底层分区面", e4)

    add("10", "生成1/4实体", [
        "curve_label( FALSE )",
        "STRING sgm_solid_2surface_created_ids[VIRTUAL]",
        call("sgm_const_solid_2surface_v1", '"1"', "TRUE", '"Surface 48:50"', '"Surface 60:62"',
             "sgm_solid_2surface_created_ids"),
        call("sgm_const_solid_2surface_v1", '"4"', "TRUE", '"Surface 60:64"', '"Surface 65:69"',
             "sgm_solid_2surface_created_ids"),
        call("sgm_const_solid_2surface_v1", '"9"', "TRUE", '"Surface 40 41 43"', '"Surface 4 5 9"',
             "sgm_solid_2surface_created_ids"),
    ])

    add("11", "实体镜像得到完整模型", [
        "STRING sgm_transform_solid_created_ids[VIRTUAL]",
        call("ge_transform_mirror", '"12"', '"solid"', '"Coord 0.1"', "0.", "TRUE", "FALSE",
             '"Solid 1:11"', "sgm_transform_solid_created_ids"),
        call("ge_transform_mirror", '"23"', '"solid"', '"Coord 0.3"', "0.", "TRUE", "FALSE",
             '"Solid 1:22"', "sgm_transform_solid_created_ids"),
    ])

    add("12", "划分Hex8网格", [
        'ui_exec_function( "mesh_seed_display_mgr", "init" )',
        "INTEGER fem_create_mesh_solid_num_nodes",
        "INTEGER fem_create_mesh_solid_num_elems",
        "STRING fem_create_mesh_s_nodes_created[VIRTUAL]",
        "STRING fem_create_mesh_s_elems_created[VIRTUAL]",
        call("fem_create_mesh_sol_5", '"Solid 1:44"', '"IsoMesh"', '"Hex8"', "1", f'["{num(h)}"]',
             "49152", "0", "1", "0", "1", "0.", '""', '"#"', '"#"', '"Coord 0"', '"Coord 0"',
             "fem_create_mesh_solid_num_nodes", "fem_create_mesh_solid_num_elems",
             "fem_create_mesh_s_nodes_created", "fem_create_mesh_s_elems_created"),
        "mesh_seed_display_mgr.erase(  )",
    ], timeout=900)

    add("13", "节点合并Equivalence", [
        "REAL fem_equiv_all_x_equivtol_ab",
        "INTEGER fem_equiv_all_x_segment",
        call("fem_equiv_all_group4", '[" "]', "0", '""', "1", "1", real(tol), "FALSE",
             "fem_equiv_all_x_equivtol_ab", "fem_equiv_all_x_segment"),
        "display_cleanup(  )",
    ], timeout=600)

    add("14", "自由面检查", [
        "verify_boundaries_display_mgr.initialize(  )",
        "gm_plot_erase_geometry( 0 )",
        'verify_boundaries_display_mgr.plot( "Free_Faces" )',
        "uil_toolbar.wireframe(  )",
    ], timeout=300)

    add("15", "单元质量Jacobian检查", [
        "verify_boundaries_display_mgr.erase(  )",
        'fem_verify_reset_graphics( "WIREFRAME", "default_group", 0, "default_viewport" )',
        "$? NO 11111",
        "STRING fem_verify_elem_jac_group_label[32]",
        "REAL fem_verify_elem_jacob_min_value",
        "INTEGER fem_verify_elem_jacob_min_el_id",
        "REAL fem_verify_elem_jacob_max_value",
        "INTEGER fem_verify_elem_jacob_max_el_id",
        "INTEGER fem_verify_elem_jacobr_table_id",
        call("fem_verify_elem_jacobratio", "fem_verify_elem_jac_group_label",
             "fem_verify_elem_jacob_min_value", "fem_verify_elem_jacob_min_el_id",
             "fem_verify_elem_jacob_max_value", "fem_verify_elem_jacob_max_el_id",
             "fem_verify_elem_jacobr_table_id"),
        "res_data_load_elem_scalar( 0, fem_verify_elem_jacobr_table_id )",
        'res_data_title( 0, "ENodal", "Scalar", 1, [""] )',
        call("res_display_fringe_create", '""', '"FreeFaces"', "1", '["GR:default_group"]', "12",
             '["Range:Fri_default_Fringe"', '"RangeOverwrite:ON"', '"FringeStyle:Discrete/Smooth"',
             '"Shade:None"', '"ElemEdge:FreeEdge,Blue,Solid,1"', '"Shrink:0"', '"TitleDisplay:ON"',
             '"MinMaxDisplay:ON"', '"ValueDisplay:OFF"', '"Filter:None"', '"ScaleFactor:1.0"',
             '"LabelStyle:Exponential,12,White,3"]', "TRUE"),
        # jou 里这里还有一条 ga_range_calculate_auto(...)，但它后几个参数是输出数组，照抄常量
        # 会报 "Constant used where writable variable needed" 并中止；删掉后色带不受影响（实测）。
        'res_display_fringe_post( "", 0, "ENodal", TRUE, TRUE )',
    ], timeout=300)

    add("16", "保存数据库", ["uil_primary_file.db_save(  )"], view=None)
    return S
