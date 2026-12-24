import math
import os
import sqlite3
import flet as ft
import flet.canvas as cv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "obmotchik_pro.db")

WIRE_GAUGE = [
    (0.200, 0.235), (0.224, 0.260), (0.250, 0.287), (0.280, 0.320), (0.315, 0.356),
    (0.355, 0.399), (0.380, 0.425), (0.400, 0.446), (0.425, 0.472), (0.450, 0.498),
    (0.475, 0.524), (0.500, 0.551), (0.530, 0.582), (0.560, 0.613), (0.600, 0.654),
    (0.630, 0.685), (0.670, 0.727), (0.710, 0.768), (0.750, 0.809), (0.800, 0.861),
    (0.850, 0.912), (0.900, 0.963), (0.950, 1.015), (1.000, 1.066), (1.060, 1.128),
    (1.120, 1.189), (1.180, 1.251), (1.250, 1.322), (1.320, 1.394), (1.400, 1.476),
    (1.500, 1.578), (1.600, 1.680), (1.700, 1.782), (1.800, 1.884), (1.900, 1.986),
    (2.000, 2.088), (2.120, 2.210), (2.240, 2.332), (2.360, 2.454), (2.500, 2.596)
]


def parse_float(val):
    return float(str(val).strip().replace(",", "."))


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS motors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            power_kw REAL NOT NULL,
            rpm INTEGER NOT NULL,
            voltage INTEGER NOT NULL,
            conn_type TEXT NOT NULL,
            da REAL NOT NULL,
            di REAL NOT NULL,
            length REAL NOT NULL,
            slots INTEGER NOT NULL,
            slot_type TEXT NOT NULL,
            b1 REAL NOT NULL,
            b2 REAL NOT NULL,
            hp REAL NOT NULL,
            layers INTEGER NOT NULL,
            step_y INTEGER NOT NULL
        )
    """)
    c.execute("SELECT COUNT(*) FROM motors")
    if c.fetchone()[0] == 0:
        presets = [
            ("АИР71В4 (0.75 кВт, 1500 об)", 0.75, 1500, 380, "Y", 115, 70, 75, 24, "trap", 5.8, 3.8, 11.5, 1, 6),
            ("АИР80В4 (1.5 кВт, 1500 об)", 1.5, 1500, 380, "Y", 130, 80, 95, 24, "trap", 6.4, 4.2, 12.5, 1, 6),
            ("АИР90L4 (2.2 кВт, 1500 об)", 2.2, 1500, 380, "Y", 146, 90, 110, 24, "trap", 7.0, 4.6, 13.5, 1, 6),
            ("АИР100L4 (4.0 кВт, 1500 об)", 4.0, 1500, 380, "Y", 175, 110, 115, 36, "trap", 7.8, 5.2, 14.5, 1, 9),
            ("АИР112М4 (5.5 кВт, 1500 об)", 5.5, 1500, 380, "D", 184, 118, 130, 36, "trap", 8.2, 5.5, 15.5, 1, 9),
            ("АИР132S4 (7.5 кВт, 1500 об)", 7.5, 1500, 380, "D", 215, 138, 135, 36, "trap", 9.0, 6.0, 17.5, 2, 7),
            ("АИР132М4 (11.0 кВт, 1500 об)", 11.0, 1500, 380, "D", 215, 138, 175, 36, "trap", 9.0, 6.0, 17.5, 2, 7),
            ("АИР100L2 (4.0 кВт, 3000 об)", 4.0, 3000, 380, "Y", 163, 92, 120, 24, "trap", 7.6, 5.0, 15.0, 1, 10),
            ("АИР100L6 (2.2 кВт, 1000 об)", 2.2, 1000, 380, "Y", 163, 108, 125, 36, "trap", 6.8, 4.5, 13.5, 1, 6),
            ("АИР160S4 (15.0 кВт, 1500 об)", 15.0, 1500, 380, "D", 260, 170, 165, 48, "trap", 8.8, 5.8, 19.0, 2, 10),
        ]
        c.executemany("""
            INSERT INTO motors (name, power_kw, rpm, voltage, conn_type, da, di, length, slots, slot_type, b1, b2, hp, layers, step_y)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, presets)
    conn.commit()
    conn.close()


def pick_wire(d_calc):
    for d_bare, d_ins in WIRE_GAUGE:
        if d_bare >= d_calc - 0.005:
            return d_bare, d_ins
    return WIRE_GAUGE[-1]


def calculate_winding(P, n1, Ul, conn, Da, Di, l1, Z, slot_type, b1, b2, hp, layers, y):
    if P <= 0 or n1 <= 0 or Ul <= 0 or Da <= Di or Di <= 0 or l1 <= 0 or Z < 6 or hp <= 0 or y < 1:
        raise ValueError("Проверьте размеры статора и пазов (все значения > 0, а Da > Di)")
    if b1 <= 0 or (slot_type != "rect" and b2 <= 0):
        raise ValueError("Ширина паза должна быть больше 0")

    p = max(1, round(3000 / n1))
    two_p = 2 * p
    q = Z / (3.0 * two_p)

    eta = 0.80 if P < 1.5 else (0.85 if P <= 7.5 else 0.89)
    cosphi = 0.79 if n1 <= 1000 else (0.84 if n1 == 1500 else 0.87)

    Uph = Ul / math.sqrt(3) if conn == "Y" else Ul
    Il = (P * 1000.0) / (math.sqrt(3) * Ul * eta * cosphi)
    Iph = Il if conn == "Y" else Il / math.sqrt(3)

    l_delta = l1 * 0.95
    tau = (math.pi * Di) / two_p
    y0 = max(1.0, Z / two_p)
    ky = max(0.2, abs(math.sin((y / y0) * (math.pi / 2.0))))
    q_int = max(1, round(q))
    kr = math.sin(math.pi / 6.0) / (q_int * math.sin(math.pi / (6.0 * q_int)))
    kob = max(0.80, ky * kr)

    B_delta = 0.72 if p == 1 else (0.78 if p == 2 else 0.83)
    Phi = (2.0 / math.pi) * B_delta * (tau / 1000.0) * (l_delta / 1000.0)

    w_ph_calc = (0.95 * Uph) / (4.44 * 50.0 * kob * Phi)
    u_slot_calc = (6.0 * w_ph_calc) / Z

    if layers == 2:
        u_slot = max(2, round(u_slot_calc / 2.0) * 2)
        w_coil = u_slot // 2
    else:
        u_slot = max(1, round(u_slot_calc))
        w_coil = u_slot

    w_ph_fact = (u_slot * Z) / 6.0

    if slot_type == "rect":
        S_slot = b1 * hp
    elif slot_type == "trap":
        S_slot = ((b1 + b2) / 2.0) * hp
    else:
        b_avg = (b1 + b2) / 2.0
        S_slot = b_avg * max(0, hp - b_avg / 4.0) + (math.pi / 8.0) * (b1**2 + b2**2)

    S_useful = max(1.0, S_slot - 0.25 * (2 * hp + b1 + b2) - 1.8 * ((b1 + b2) / 2.0))

    S_wire_req = Iph / 5.5
    d_req = math.sqrt((4.0 * S_wire_req) / math.pi)
    d_bare, d_ins = pick_wire(d_req)
    d_bare_2, _ = pick_wire(d_req / math.sqrt(2.0))

    k_fill = (u_slot * (math.pi * (d_ins**2) / 4.0)) / S_useful
    l_lob = 1.35 * ((math.pi * (Di + hp)) / two_p) * (y / y0) + 20.0
    l_turn = 2.0 * (l1 + l_lob)
    weight_kg = ((3.0 * w_ph_fact * l_turn) / 1000.0) * (math.pi * (d_bare**2) / 4.0) * 8.9 * 1.08 / 1000.0
    R_phase = (0.0175 * (w_ph_fact * l_turn / 1000.0)) / (math.pi * (d_bare**2) / 4.0)

    coils = []
    q_zone = max(1, round(q))
    total_coils = (Z // 2) if layers == 1 else Z

    for c_idx in range(total_coils):
        if layers == 2:
            s_start = c_idx + 1
        else:
            grp_i = c_idx // q_zone
            pos_i = c_idx % q_zone
            s_start = ((grp_i * 2 * q_zone + pos_i) % Z) + 1

        s_end = ((s_start - 1 + y) % Z) + 1
        zone = ((s_start - 1) // q_zone) % 6
        phase = ["A", "C", "B", "A", "C", "B"][zone]
        direction = ["+", "-", "+", "-", "+", "-"][zone]
        group_num = ((s_start - 1) // (3 * q_zone)) + 1

        coils.append({
            "num": c_idx + 1,
            "phase": phase,
            "direction": direction,
            "group": group_num,
            "start": s_start,
            "end": s_end,
            "turns": w_coil
        })

    # Расчет межкатушечных перемычек (конец-конец / начало-начало для последовательного соединения)
    jumpers = []
    for ph in ["A", "B", "C"]:
        ph_coils = [c for c in coils if c["phase"] == ph]
        # Группируем по полюсным зонам (group + direction)
        groups = []
        for c in ph_coils:
            if not groups or groups[-1]["dir"] != c["direction"]:
                groups.append({"dir": c["direction"], "items": [c]})
            else:
                groups[-1]["items"].append(c)

        for g_idx in range(len(groups) - 1):
            g_curr = groups[g_idx]
            g_next = groups[g_idx + 1]
            # Выход текущей группы -> вход следующей группы (встречно-последовательно: конец к концу)
            out_slot = g_curr["items"][-1]["end"]
            in_slot = g_next["items"][-1]["end"]
            jumpers.append({
                "phase": ph,
                "from_slot": out_slot,
                "to_slot": in_slot,
                "label": f"{ph}: К{g_idx+1}→К{g_idx+2}"
            })

        # Начало и конец всей фазы (U1/U2, V1/V2, W1/W2)
        if groups:
            lead_start = groups[0]["items"][0]["start"]
            lead_end = groups[-1]["items"][0]["start"] if len(groups) % 2 == 0 else groups[-1]["items"][-1]["end"]
        else:
            lead_start, lead_end = 1, 2
        jumpers.append({
            "phase": ph,
            "lead_start": lead_start,
            "lead_end": lead_end,
            "is_terminal": True
        })

    return {
        "w_coil": w_coil,
        "u_slot": u_slot,
        "step_str": f"1 - {y + 1}",
        "d_bare": d_bare,
        "d_bare_2": d_bare_2,
        "k_fill": round(k_fill, 2),
        "weight_kg": round(weight_kg, 2),
        "R_phase": round(R_phase, 3),
        "slots": Z,
        "layers": layers,
        "conn_type": conn,
        "q": q,
        "coils": coils,
        "jumpers": jumpers
    }


def main(page: ft.Page):
    init_db()
    page.title = "Обмотчик PRO"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = "#0F172A"
    page.padding = 0

    state = {"calc": None, "zoom": 1.0}

    tf_power = ft.TextField(label="Мощность (кВт)", value="4.0", keyboard_type=ft.KeyboardType.NUMBER, expand=True, dense=True)
    dd_rpm = ft.Dropdown(
        label="Обороты", value="1500", expand=True, dense=True,
        options=[
            ft.dropdown.Option("3000", "3000 (2 пол.)"),
            ft.dropdown.Option("1500", "1500 (4 пол.)"),
            ft.dropdown.Option("1000", "1000 (6 пол.)"),
            ft.dropdown.Option("750", "750 (8 пол.)"),
        ]
    )
    tf_volt = ft.TextField(label="Напряжение (В)", value="380", keyboard_type=ft.KeyboardType.NUMBER, expand=True, dense=True)
    dd_conn = ft.Dropdown(
        label="Схема", value="Y", expand=True, dense=True,
        options=[
            ft.dropdown.Option("Y", "Звезда (Y)"),
            ft.dropdown.Option("D", "Треугольник (Δ)"),
        ]
    )
    tf_da = ft.TextField(label="Наруж. Da (мм)", value="175", keyboard_type=ft.KeyboardType.NUMBER, expand=True, dense=True)
    tf_di = ft.TextField(label="Внутр. Di (мм)", value="110", keyboard_type=ft.KeyboardType.NUMBER, expand=True, dense=True)
    tf_len = ft.TextField(label="Длина l1 (мм)", value="115", keyboard_type=ft.KeyboardType.NUMBER, expand=True, dense=True)
    dd_slots = ft.Dropdown(
        label="Пазы Z", value="36", expand=True, dense=True,
        options=[ft.dropdown.Option(str(x)) for x in [18, 24, 30, 36, 48, 54, 60, 72]]
    )
    dd_slot_type = ft.Dropdown(
        label="Вид паза", value="trap", expand=True, dense=True,
        options=[
            ft.dropdown.Option("trap", "Трапеция"),
            ft.dropdown.Option("oval", "Овальный"),
            ft.dropdown.Option("rect", "Прямоуг."),
        ]
    )
    tf_b1 = ft.TextField(label="Шир. верх b1", value="7.8", keyboard_type=ft.KeyboardType.NUMBER, expand=True, dense=True)
    tf_b2 = ft.TextField(label="Шир. низ b2", value="5.2", keyboard_type=ft.KeyboardType.NUMBER, expand=True, dense=True)
    tf_hp = ft.TextField(label="Высота hp", value="14.5", keyboard_type=ft.KeyboardType.NUMBER, expand=True, dense=True)
    dd_layers = ft.Dropdown(
        label="Слои", value="1", expand=True, dense=True,
        options=[
            ft.dropdown.Option("1", "1 слой"),
            ft.dropdown.Option("2", "2 слоя"),
        ]
    )
    tf_step = ft.TextField(label="Шаг (y)", value="9", keyboard_type=ft.KeyboardType.NUMBER, expand=True, dense=True)

    def auto_update_step(e=None):
        try:
            Z = int(dd_slots.value)
            rpm = int(dd_rpm.value)
            layers = int(dd_layers.value)
            two_p = max(2, round(6000 / rpm))
            y0 = max(1, round(Z / two_p))
            tf_step.value = str(y0 if layers == 1 else max(1, round(y0 * 0.83)))
            page.update()
        except Exception:
            pass

    dd_slots.on_change = auto_update_step
    dd_rpm.on_change = auto_update_step
    dd_layers.on_change = auto_update_step

    results_grid = ft.Column(spacing=8)
    scheme_canvas = cv.Canvas(width=1400, height=430)
    terminal_canvas = cv.Canvas(width=340, height=130)
    coils_column = ft.Column(spacing=4)

    def make_metric_card(title, value, color="#34D399"):
        return ft.Container(
            content=ft.Column([
                ft.Text(title, size=11, color="#94A3B8"),
                ft.Text(value, size=16, weight=ft.FontWeight.BOLD, color=color),
            ], spacing=2),
            bgcolor="#1E293B",
            border=ft.border.all(1, "#334155"),
            border_radius=8,
            padding=10,
            expand=True
        )

    def draw_terminal_box(conn_type):
        shapes = [
            cv.Rect(0, 0, 340, 130, border_radius=8, paint=ft.Paint(color="#1E293B")),
            cv.Text(170, 16, f"Клеммная коробка БРНО: {'ЗВЕЗДА (Y)' if conn_type == 'Y' else 'ТРЕУГОЛЬНИК (Δ)'}",
                    alignment=ft.alignment.center,
                    style=ft.TextStyle(size=12, weight=ft.FontWeight.BOLD, color="#38BDF8"))
        ]
        # Верхний ряд клемм: W2, U2, V2
        # Нижний ряд клемм: U1, V1, W1
        xs = [75, 170, 265]
        top_names = ["W2", "U2", "V2"]
        bot_names = ["U1", "V1", "W1"]
        top_cols = ["#3B82F6", "#EF4444", "#22C55E"]
        bot_cols = ["#EF4444", "#22C55E", "#3B82F6"]

        # Перемычки БРНО
        p_bar = ft.Paint(color="#FBBF24", stroke_width=4, style=ft.PaintingStyle.STROKE)
        if conn_type == "Y":
            # Горизонтальная перемычка по верхнему ряду W2 - U2 - V2
            shapes.append(cv.Line(xs[0], 48, xs[2], 48, paint=p_bar))
        else:
            # Три вертикальные перемычки (W2-U1, U2-V1, V2-W1)
            for x in xs:
                shapes.append(cv.Line(x, 48, x, 95, paint=p_bar))

        for idx in range(3):
            x = xs[idx]
            shapes.append(cv.Circle(x, 48, 13, paint=ft.Paint(color=top_cols[idx])))
            shapes.append(cv.Text(x, 48, top_names[idx], alignment=ft.alignment.center,
                                  style=ft.TextStyle(size=10, weight=ft.FontWeight.BOLD, color="#FFFFFF")))
            shapes.append(cv.Circle(x, 95, 13, paint=ft.Paint(color=bot_cols[idx])))
            shapes.append(cv.Text(x, 95, bot_names[idx], alignment=ft.alignment.center,
                                  style=ft.TextStyle(size=10, weight=ft.FontWeight.BOLD, color="#FFFFFF")))
            # Подвод сети L1, L2, L3 снизу
            shapes.append(cv.Line(x, 108, x, 124, paint=ft.Paint(color="#94A3B8", stroke_width=2)))
            shapes.append(cv.Text(x + 14, 118, f"L{idx+1}", alignment=ft.alignment.center,
                                  style=ft.TextStyle(size=10, color="#94A3B8")))

        terminal_canvas.shapes = shapes
        terminal_canvas.update()

    def draw_winding_diagram():
        d = state["calc"]
        if not d:
            return
        Z = d["slots"]
        zoom = state["zoom"]
        slot_w = 38 * zoom
        left_pad = 40 * zoom
        total_w = left_pad * 2 + Z * slot_w
        total_h = 430
        top_y = 110
        bot_y = 220

        scheme_canvas.width = total_w
        scheme_canvas.height = total_h
        shapes = []

        shapes.append(cv.Rect(0, 0, total_w, total_h, paint=ft.Paint(color="#0B1120")))

        # Пазы и номера
        for i in range(1, Z + 1):
            x = left_pad + (i - 1) * slot_w
            shapes.append(cv.Line(x, top_y, x, bot_y, paint=ft.Paint(color="#475569", stroke_width=2.5)))
            shapes.append(cv.Rect(
                x - 11 * zoom, (top_y + bot_y) / 2 - 10, 22 * zoom, 20,
                border_radius=4, paint=ft.Paint(color="#1E293B")
            ))
            shapes.append(cv.Text(
                x, (top_y + bot_y) / 2, str(i),
                alignment=ft.alignment.center,
                style=ft.TextStyle(size=max(9, int(11 * zoom)), weight=ft.FontWeight.BOLD, color="#F8FAFC")
            ))

        colors = {"A": "#EF4444", "B": "#22C55E", "C": "#3B82F6"}

        # Отрисовка катушек
        for idx, c in enumerate(d["coils"]):
            x1 = left_pad + (c["start"] - 1) * slot_w
            x2 = left_pad + (c["end"] - 1) * slot_w
            col = colors[c["phase"]]
            h_off = 22 + (idx % 4) * 14

            p_top = ft.Paint(color=col, stroke_width=2.2, style=ft.PaintingStyle.STROKE)
            p_bot = ft.Paint(color=col, stroke_width=1.6, style=ft.PaintingStyle.STROKE)

            if c["end"] > c["start"]:
                mid_x = (x1 + x2) / 2
                shapes.append(cv.Path([
                    cv.Path.MoveTo(x1, top_y),
                    cv.Path.LineTo(mid_x, top_y - h_off),
                    cv.Path.LineTo(x2, top_y)
                ], paint=p_top))
                shapes.append(cv.Path([
                    cv.Path.MoveTo(x1, bot_y),
                    cv.Path.LineTo(mid_x, bot_y + h_off),
                    cv.Path.LineTo(x2, bot_y)
                ], paint=p_bot))
            else:
                r_edge = left_pad + (Z - 1) * slot_w + 20 * zoom
                l_edge = left_pad - 20 * zoom
                shapes.append(cv.Path([
                    cv.Path.MoveTo(x1, top_y),
                    cv.Path.LineTo(x1 + 12 * zoom, top_y - h_off),
                    cv.Path.LineTo(r_edge, top_y - h_off)
                ], paint=p_top))
                shapes.append(cv.Path([
                    cv.Path.MoveTo(l_edge, top_y - h_off),
                    cv.Path.LineTo(x2 - 12 * zoom, top_y - h_off),
                    cv.Path.LineTo(x2, top_y)
                ], paint=p_top))
                shapes.append(cv.Path([
                    cv.Path.MoveTo(x1, bot_y),
                    cv.Path.LineTo(x1 + 12 * zoom, bot_y + h_off),
                    cv.Path.LineTo(r_edge, bot_y + h_off)
                ], paint=p_bot))
                shapes.append(cv.Path([
                    cv.Path.MoveTo(l_edge, bot_y + h_off),
                    cv.Path.LineTo(x2 - 12 * zoom, bot_y + h_off),
                    cv.Path.LineTo(x2, bot_y)
                ], paint=p_bot))

            # Стрелки направления тока
            ay = top_y + 22
            p_arr = ft.Paint(color=col, style=ft.PaintingStyle.FILL)
            if c["direction"] == "+":
                shapes.append(cv.Path([
                    cv.Path.MoveTo(x1, ay - 6),
                    cv.Path.LineTo(x1 - 4, ay + 4),
                    cv.Path.LineTo(x1 + 4, ay + 4),
                    cv.Path.Close()
                ], paint=p_arr))
            else:
                shapes.append(cv.Path([
                    cv.Path.MoveTo(x1, ay + 6),
                    cv.Path.LineTo(x1 - 4, ay - 4),
                    cv.Path.LineTo(x1 + 4, ay - 4),
                    cv.Path.Close()
                ], paint=p_arr))

        # Отрисовка межкатушечных перемычек (шины внизу под лобовыми частями)
        bus_y_map = {"A": 310, "B": 330, "C": 350}
        term_names = {"A": ("U1", "U2"), "B": ("V1", "V2"), "C": ("W1", "W2")}

        for j in d["jumpers"]:
            col = colors[j["phase"]]
            by = bus_y_map[j["phase"]]
            if not j.get("is_terminal"):
                x_from = left_pad + (j["from_slot"] - 1) * slot_w
                x_to = left_pad + (j["to_slot"] - 1) * slot_w
                p_jump = ft.Paint(color=col, stroke_width=2.0, style=ft.PaintingStyle.STROKE)
                shapes.append(cv.Path([
                    cv.Path.MoveTo(x_from, bot_y + 20),
                    cv.Path.LineTo(x_from, by),
                    cv.Path.LineTo(x_to, by),
                    cv.Path.LineTo(x_to, bot_y + 20)
                ], paint=p_jump))
                shapes.append(cv.Circle(x_from, by, 3, paint=ft.Paint(color="#FBBF24")))
                shapes.append(cv.Circle(x_to, by, 3, paint=ft.Paint(color="#FBBF24")))
            else:
                # Выводы начал и концов фаз (U1/U2, V1/V2, W1/W2)
                t_start, t_end = term_names[j["phase"]]
                xs_lead = left_pad + (j["lead_start"] - 1) * slot_w
                xe_lead = left_pad + (j["lead_end"] - 1) * slot_w

                shapes.append(cv.Line(xs_lead, bot_y + 15, xs_lead, 395, paint=ft.Paint(color=col, stroke_width=2.4)))
                shapes.append(cv.Circle(xs_lead, 405, 12, paint=ft.Paint(color=col)))
                shapes.append(cv.Text(xs_lead, 405, t_start, alignment=ft.alignment.center,
                                      style=ft.TextStyle(size=9, weight=ft.FontWeight.BOLD, color="#FFFFFF")))

                shapes.append(cv.Line(xe_lead, bot_y + 15, xe_lead, 395, paint=ft.Paint(color=col, stroke_width=2.4)))
                shapes.append(cv.Circle(xe_lead, 405, 12, paint=ft.Paint(color="#1E293B")))
                shapes.append(cv.Circle(xe_lead, 405, 12, paint=ft.Paint(color=col, stroke_width=2, style=ft.PaintingStyle.STROKE)))
                shapes.append(cv.Text(xe_lead, 405, t_end, alignment=ft.alignment.center,
                                      style=ft.TextStyle(size=9, weight=ft.FontWeight.BOLD, color="#FFFFFF")))

        scheme_canvas.shapes = shapes
        scheme_canvas.update()
        draw_terminal_box(d["conn_type"])

    def run_calc(e=None):
        try:
            res = calculate_winding(
                parse_float(tf_power.value), int(dd_rpm.value), parse_float(tf_volt.value), dd_conn.value,
                parse_float(tf_da.value), parse_float(tf_di.value), parse_float(tf_len.value), int(dd_slots.value),
                dd_slot_type.value, parse_float(tf_b1.value), parse_float(tf_b2.value), parse_float(tf_hp.value),
                int(dd_layers.value), int(parse_float(tf_step.value))
            )
            state["calc"] = res

            fill_col = "#34D399" if res["k_fill"] <= 0.75 else "#F87171"
            fill_txt = f"{res['k_fill']} (Ок)" if res["k_fill"] <= 0.75 else f"{res['k_fill']} (Туго!)"

            results_grid.controls = [
                ft.Row([
                    make_metric_card("Витков в катушке", f"{res['w_coil']} вит."),
                    make_metric_card("Шаг по пазам", res["step_str"]),
                ], spacing=8),
                ft.Row([
                    make_metric_card("Провод (медь)", f"{res['d_bare']} мм"),
                    make_metric_card("Если в 2 нити", f"2 × {res['d_bare_2']} мм"),
                ], spacing=8),
                ft.Row([
                    make_metric_card("Заполнение паза", fill_txt, fill_col),
                    make_metric_card("Вес меди (+8%)", f"{res['weight_kg']} кг"),
                ], spacing=8),
                ft.Row([
                    make_metric_card("Проводников в пазу", f"{res['u_slot']} шт."),
                    make_metric_card("Сопротивление фазы", f"{res['R_phase']} Ом"),
                ], spacing=8),
            ]

            coils_column.controls.clear()
            badge_colors = {"A": "#7F1D1D", "B": "#14532D", "C": "#1E3A8A"}
            for c in res["coils"]:
                coils_column.controls.append(
                    ft.Container(
                        content=ft.Row([
                            ft.Text(f"№{c['num']:02d}", width=34, weight=ft.FontWeight.BOLD, size=12),
                            ft.Text(f"Фаза {c['phase']}", width=58, weight=ft.FontWeight.BOLD, size=12),
                            ft.Text(f"Пазы: {c['start']} → {c['end']}", expand=True, weight=ft.FontWeight.BOLD, size=13),
                            ft.Text(f"{c['turns']} вит. ({c['direction']})", size=12, color="#E2E8F0"),
                        ]),
                        bgcolor=badge_colors[c["phase"]],
                        border_radius=6,
                        padding=ft.padding.symmetric(horizontal=10, vertical=6)
                    )
                )

            draw_winding_diagram()
            page.update()
        except Exception as ex:
            page.snack_bar = ft.SnackBar(ft.Text(f"Проверьте введенные числа: {ex}"), bgcolor="#EF4444")
            page.snack_bar.open = True
            page.update()

    def zoom_in(e):
        state["zoom"] = min(2.0, state["zoom"] + 0.2)
        draw_winding_diagram()

    def zoom_out(e):
        state["zoom"] = max(0.6, state["zoom"] - 0.2)
        draw_winding_diagram()

    db_list_col = ft.Column(spacing=8)
    tf_save_name = ft.TextField(label="Название двигателя для сохранения в базу", expand=True, dense=True)

    def load_motor_from_db(m):
        tf_power.value = str(m["power_kw"])
        dd_rpm.value = str(m["rpm"])
        tf_volt.value = str(m["voltage"])
        dd_conn.value = m["conn_type"]
        tf_da.value = str(m["da"])
        tf_di.value = str(m["di"])
        tf_len.value = str(m["length"])
        dd_slots.value = str(m["slots"])
        dd_slot_type.value = m["slot_type"]
        tf_b1.value = str(m["b1"])
        tf_b2.value = str(m["b2"])
        tf_hp.value = str(m["hp"])
        dd_layers.value = str(m["layers"])
        tf_step.value = str(m["step_y"])
        run_calc()
        nav_bar.selected_index = 0
        on_nav_change(None)
        page.snack_bar = ft.SnackBar(ft.Text(f"Загружено: {m['name']}"), bgcolor="#10B981")
        page.snack_bar.open = True
        page.update()

    def delete_motor_from_db(motor_id):
        conn = sqlite3.connect(DB_PATH)
        conn.execute("DELETE FROM motors WHERE id = ?", (motor_id,))
        conn.commit()
        conn.close()
        refresh_db_view()
        page.update()

    def save_current_to_db(e):
        name = tf_save_name.value.strip()
        if not name:
            page.snack_bar = ft.SnackBar(ft.Text("Введите название двигателя!"), bgcolor="#EF4444")
            page.snack_bar.open = True
            page.update()
            return
        try:
            conn = sqlite3.connect(DB_PATH)
            conn.execute("""
                INSERT INTO motors (name, power_kw, rpm, voltage, conn_type, da, di, length, slots, slot_type, b1, b2, hp, layers, step_y)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                name, parse_float(tf_power.value), int(dd_rpm.value), int(parse_float(tf_volt.value)), dd_conn.value,
                parse_float(tf_da.value), parse_float(tf_di.value), parse_float(tf_len.value), int(dd_slots.value),
                dd_slot_type.value, parse_float(tf_b1.value), parse_float(tf_b2.value), parse_float(tf_hp.value),
                int(dd_layers.value), int(parse_float(tf_step.value))
            ))
            conn.commit()
            conn.close()
            tf_save_name.value = ""
            refresh_db_view()
            page.snack_bar = ft.SnackBar(ft.Text("Двигатель сохранен в базу!"), bgcolor="#10B981")
            page.snack_bar.open = True
            page.update()
        except Exception as ex:
            page.snack_bar = ft.SnackBar(ft.Text(f"Ошибка сохранения: {ex}"), bgcolor="#EF4444")
            page.snack_bar.open = True
            page.update()

    def refresh_db_view():
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM motors ORDER BY id DESC").fetchall()
        conn.close()
        db_list_col.controls.clear()
        for r in rows:
            m = dict(r)
            db_list_col.controls.append(
                ft.Container(
                    content=ft.Row([
                        ft.Column([
                            ft.Text(m["name"], weight=ft.FontWeight.BOLD, size=14, color="#38BDF8"),
                            ft.Text(
                                f"Железо: {m['da']}×{m['di']}×{m['length']} мм | Пазов: {m['slots']} | Шаг 1-{m['step_y']+1}",
                                size=11, color="#94A3B8"
                            )
                        ], expand=True, spacing=2),
                        ft.IconButton(
                            icon=ft.Icons.PLAY_ARROW_ROUNDED, icon_color="#34D399",
                            tooltip="Загрузить", on_click=lambda e, item=m: load_motor_from_db(item)
                        ),
                        ft.IconButton(
                            icon=ft.Icons.DELETE_OUTLINE, icon_color="#F87171",
                            tooltip="Удалить", on_click=lambda e, mid=m["id"]: delete_motor_from_db(mid)
                        )
                    ]),
                    bgcolor="#1E293B",
                    border=ft.border.all(1, "#334155"),
                    border_radius=8,
                    padding=10
                )
            )

    tab_calc_view = ft.Column([
        ft.Text("Замеры статора и шильдик", size=15, weight=ft.FontWeight.BOLD, color="#38BDF8"),
        ft.Row([tf_power, dd_rpm], spacing=8),
        ft.Row([tf_volt, dd_conn], spacing=8),
        ft.Row([tf_da, tf_di, tf_len], spacing=8),
        ft.Row([dd_slots, dd_slot_type], spacing=8),
        ft.Row([tf_b1, tf_b2, tf_hp], spacing=8),
        ft.Row([dd_layers, tf_step], spacing=8),
        ft.ElevatedButton(
            "РАССЧИТАТЬ И ПОСТРОИТЬ СХЕМУ",
            icon=ft.Icons.CALCULATE,
            bgcolor="#38BDF8",
            color="#0F172A",
            width=1000,
            height=45,
            on_click=run_calc
        ),
        ft.Divider(color="#334155"),
        ft.Text("Результаты для намотки", size=15, weight=ft.FontWeight.BOLD, color="#34D399"),
        results_grid,
        ft.Row([tf_save_name, ft.ElevatedButton("В базу", bgcolor="#10B981", color="#0F172A", on_click=save_current_to_db)], spacing=8)
    ], scroll=ft.ScrollMode.AUTO, expand=True, spacing=10)

    tab_scheme_view = ft.Column([
        ft.Row([
            ft.Text("Развернутая схема + перемычки", size=15, weight=ft.FontWeight.BOLD, color="#38BDF8", expand=True),
            ft.IconButton(icon=ft.Icons.ZOOM_OUT, on_click=zoom_out),
            ft.IconButton(icon=ft.Icons.ZOOM_IN, on_click=zoom_in),
        ]),
        ft.Row([
            ft.Container(width=12, height=12, bgcolor="#EF4444", border_radius=2), ft.Text("Фаза A (U1/U2)", size=11),
            ft.Container(width=12, height=12, bgcolor="#22C55E", border_radius=2), ft.Text("Фаза B (V1/V2)", size=11),
            ft.Container(width=12, height=12, bgcolor="#3B82F6", border_radius=2), ft.Text("Фаза C (W1/W2)", size=11),
        ], spacing=6),
        ft.Row([scheme_canvas], scroll=ft.ScrollMode.AUTO),
        ft.Row([terminal_canvas], alignment=ft.MainAxisAlignment.CENTER),
        ft.Text("Пошаговая карта укладки катушек:", size=14, weight=ft.FontWeight.BOLD, color="#E2E8F0"),
        coils_column
    ], scroll=ft.ScrollMode.AUTO, expand=True, spacing=10)

    tab_db_view = ft.Column([
        ft.Text("База электродвигателей и схем (SQLite)", size=15, weight=ft.FontWeight.BOLD, color="#38BDF8"),
        ft.Text("Нажмите зеленую стрелку рядом с мотором, чтобы загрузить его размеры и схему.", size=12, color="#94A3B8"),
        db_list_col
    ], scroll=ft.ScrollMode.AUTO, expand=True, spacing=10)

    body_container = ft.Container(content=tab_calc_view, padding=12, expand=True)

    def on_nav_change(e):
        idx = nav_bar.selected_index
        if idx == 0:
            body_container.content = tab_calc_view
        elif idx == 1:
            body_container.content = tab_scheme_view
        else:
            refresh_db_view()
            body_container.content = tab_db_view
        page.update()

    nav_bar = ft.NavigationBar(
        bgcolor="#1E293B",
        indicator_color="#38BDF8",
        selected_index=0,
        on_change=on_nav_change,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.TUNE, label="Расчет"),
            ft.NavigationBarDestination(icon=ft.Icons.SCHEMA, label="Схема"),
            ft.NavigationBarDestination(icon=ft.Icons.STORAGE, label="База ЭД"),
        ]
    )

    page.appbar = ft.AppBar(
        title=ft.Text("Обмотчик PRO", weight=ft.FontWeight.BOLD),
        bgcolor="#1E293B",
        center_title=True
    )

    page.add(body_container, nav_bar)
    refresh_db_view()
    run_calc()


ft.app(target=main)
