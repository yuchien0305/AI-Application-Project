# 茶謀 - AI 手搖飲店經營模擬遊戲 v0.3
# 執行方式：python -m streamlit run app.py
import math
import random

import joblib
from ai_model import MODEL_PATH, predict_demand

PRODUCTS = [
    {"name": "珍珠奶茶", "icon": "🧋", "price": 60, "cost": 25, "base": 38},
    {"name": "紅茶拿鐵", "icon": "🥛", "price": 65, "cost": 28, "base": 26},
    {"name": "四季春茶", "icon": "🍵", "price": 45, "cost": 15, "base": 30},
]
STAFF_COST = 250  # 每位員工一天的模擬成本
STAFF_CAPACITY = 50  # 每位員工每天可製作的杯數
START_CASH = 10000
CHALLENGE_DAYS = 7
PROFIT_GOAL = 12000


def get_day(seed, day):
    """產生每日環境；需求不受玩家決策影響。"""
    rng = random.Random(seed + day * 1009)
    weather = rng.choice(["晴天", "陰天", "雨天"])
    temp = rng.randint(20, 34)
    weekend = (day - 1) % 7 >= 5
    return {"weather": weather, "temp": temp, "weekend": weekend}


def baseline_demand(env):
    """模擬環境的基準需求，與 AI 預測分開。"""
    factor = {"晴天": 1.15, "陰天": 1.0, "雨天": 0.75}[env["weather"]]
    factor *= 1 + (env["temp"] - 25) * 0.025
    if env["weekend"]:
        factor *= 1.2
    return [max(1, round(p["base"] * factor)) for p in PRODUCTS]


def simulate(seed, day, prep, staff, predicted):
    env = get_day(seed, day)
    # 實際需求由獨立的模擬規則和隨機擾動產生，不使用 AI 預測值。
    baseline = baseline_demand(env)
    rng = random.Random(seed + day * 2017 + 99)
    demand = [max(0, round(x * rng.uniform(0.78, 1.25))) for x in baseline]
    possible = [min(a, b) for a, b in zip(prep, demand)]
    sold = [0] * len(PRODUCTS)
    remaining_capacity = staff * STAFF_CAPACITY
    # 輪流分配製作產能，直到沒有可完成的訂單或員工產能用盡。
    while remaining_capacity > 0 and any(s < p for s, p in zip(sold, possible)):
        for i in range(len(PRODUCTS)):
            if remaining_capacity > 0 and sold[i] < possible[i]:
                sold[i] += 1
                remaining_capacity -= 1
    revenue = sum(s * p["price"] for s, p in zip(sold, PRODUCTS))
    material_cost = sum(a * p["cost"] for a, p in zip(prep, PRODUCTS))
    labor_cost = staff * STAFF_COST
    rows = []
    for i, p in enumerate(PRODUCTS):
        rows.append({"品項": p["name"], "AI 預測需求": predicted[i], "實際需求": demand[i],
                     "備料": prep[i], "售出": sold[i], "剩餘": prep[i] - sold[i],
                     "未滿足需求": demand[i] - sold[i]})
    return {"revenue": revenue, "material_cost": material_cost, "labor_cost": labor_cost,
            "profit": revenue - material_cost - labor_cost, "rows": rows,
            "fulfillment": sum(sold) / max(1, sum(demand)),
            "waste": (sum(prep) - sum(sold)) / max(1, sum(prep))}


def new_game():
    return {"seed": random.randint(1, 1000000000), "day": 1,
            "cash": START_CASH, "stage": "setup", "history": [], "result": None}


def challenge_summary(history):
    """依七天累計數量計算整體績效；評級為遊戲規則。"""
    profit = sum(row["淨利"] for row in history)
    demand = sum(row["實際需求"] for row in history)
    sold = sum(row["售出"] for row in history)
    prep = sum(row["備料"] for row in history)
    fulfillment = sold / demand if demand else 0.0
    waste = (prep - sold) / prep if prep else 0.0
    score = round(50 * min(1, max(0, profit / PROFIT_GOAL))
                  + 30 * fulfillment + 20 * (1 - waste)) if history else 0
    grade = "S" if score >= 90 else "A" if score >= 80 else "B" if score >= 70 else "C" if score >= 60 else "D"
    return {"profit": profit, "fulfillment": fulfillment, "waste": waste,
            "score": score, "grade": grade}


def main():
    import streamlit as st
    st.set_page_config(page_title="茶謀", page_icon="🧋", layout="wide")
    st.markdown("""
    <style>
    .stApp { background: #fff8ef; color: #38291f; }
    [data-testid="stHeader"] { background: #fff8ef; }
    h1,h2,h3,p,label { color: #38291f; }
    [data-testid="stMetric"] { background: #ffffff; border: 1px solid #e8d7c6;
        border-radius: 14px; padding: 12px 16px; }
    .tea-banner { background: #754d35; color: white; padding: 24px; border-radius: 16px;
        margin-bottom: 18px; }
    .tea-banner h1, .tea-banner p { color: white; margin: 0; }
    .tea-banner p { margin-top: 6px; }
    </style>
    <div class="tea-banner"><h1>茶謀｜TEA STRATEGY</h1><p>每一杯，都是一場商業決策。 · v0.3</p></div>
    """, unsafe_allow_html=True)

    @st.cache_resource
    def load_model(path, modified_at):
        # 修改時間用於重新訓練後自動更新快取。
        return joblib.load(path)

    if not MODEL_PATH.is_file():
        st.error("找不到 demand_model.joblib，請先在 CMD 執行 python ai_model.py。")
        st.stop()
    try:
        model = load_model(str(MODEL_PATH), MODEL_PATH.stat().st_mtime_ns)
    except Exception as exc:
        st.error(f"模型載入失敗，請在相同 Python 環境重新執行 python ai_model.py：{exc}")
        st.stop()

    if "tea_game_v03" not in st.session_state:
        st.subheader("歡迎來到你的手搖飲店！")
        st.write("你有七個營業日，利用 AI 預測、備料與人力配置，挑戰最高店長評級！")
        st.info("初始資金 NT$10,000，七日累計淨利目標 NT$12,000。每天未售出的備料不保留至隔天。")
        if st.button("開始遊戲", type="primary"):
            st.session_state.tea_game_v03 = new_game()
            st.rerun()
        return

    g = st.session_state.tea_game_v03
    if g["stage"] == "setup" and g["cash"] < STAFF_COST:
        g["stage"] = "finished"
    if g["stage"] == "finished":
        st.subheader("七日經營挑戰｜最終成果")
        s = challenge_summary(g["history"])
        if len(g["history"]) < CHALLENGE_DAYS:
            st.warning("資金不足，挑戰提前結束；本次未完成七日挑戰，不授予正式評級。")
        else:
            st.success(f"挑戰完成！店長評級：{s['grade']} 級｜{s['score']} / 100 分")
        a, b, c = st.columns(3)
        a.metric("累計淨利", f"NT${s['profit']:,}")
        b.metric("需求滿足率", f"{s['fulfillment']:.1%}")
        c.metric("備料剩餘率", f"{s['waste']:.1%}")
        st.write(f"最終資金：NT${g['cash']:,}｜已營業 {len(g['history'])} 天")
        st.write("淨利目標達成！" if s["profit"] >= PROFIT_GOAL else f"距離淨利目標尚差 NT${PROFIT_GOAL - s['profit']:,}。")
        with st.expander("評級計算方式"):
            st.write("淨利目標達成率 50 分（最低 0、最高 50），需求滿足率 30 分，備料利用率 20 分。")
            st.write("S：90 分以上；A：80–89；B：70–79；C：60–69；D：低於 60。這是自訂遊戲規則，並非真實產業評分。")
        if g["history"]:
            st.dataframe(g["history"], hide_index=True, use_container_width=True)
            st.line_chart({"資金": [START_CASH] + [r["資金"] for r in g["history"]]})
            st.caption("資金走勢：第 0 日為初始資金，後續為每日結算後資金。")
        if st.button("再次挑戰", type="primary"):
            st.session_state.tea_game_v03 = new_game()
            st.rerun()
        return
    env = get_day(g["seed"], g["day"])
    predicted = predict_demand(env, model)
    suggested = [math.ceil(x * 1.1) for x in predicted]
    suggested_staff = max(1, math.ceil(sum(predicted) / STAFF_CAPACITY))
    if st.sidebar.button("重新開始遊戲"):
        del st.session_state.tea_game_v03
        st.rerun()
    st.sidebar.success("Random Forest AI 模型已載入")
    st.sidebar.caption("模型由 1,000 筆模擬營業日資料訓練；非真實店家交易資料。")
    weather_icon = {"晴天": "☀️", "陰天": "☁️", "雨天": "🌧️"}[env["weather"]]
    a, b, c, d = st.columns(4)
    a.metric("營業日", f"Day {g['day']} / {CHALLENGE_DAYS}")
    b.metric("目前資金", f"${g['cash']:,}")
    c.metric("天氣", weather_icon + " " + env["weather"])
    d.metric("氣溫", f"{env['temp']}°C")
    st.caption("假日" if env["weekend"] else "平日")
    st.progress(len(g["history"]) / CHALLENGE_DAYS, text=f"挑戰進度：已完成 {len(g['history'])} / {CHALLENGE_DAYS} 天")
    st.caption(f"累計淨利 NT${g['cash'] - START_CASH:,} ／ 目標 NT${PROFIT_GOAL:,}")

    if g["stage"] == "setup":
        st.subheader("01｜AI 智慧經營建議")
        st.caption("Random Forest 根據氣溫、天氣及平假日預測需求；備料與人力建議以規則計算。")
        for col, p, pred, qty in zip(st.columns(3), PRODUCTS, predicted, suggested):
            with col:
                st.markdown(f"**{p['icon']} {p['name']}**")
                st.write(f"售價 ${p['price']} ｜每杯備料成本 ${p['cost']}")
                st.metric("AI 預測需求", f"{pred} 杯")
                st.caption(f"建議備料：{qty} 杯")
        st.info(f"預估總需求 {sum(predicted)} 杯，建議安排 {suggested_staff} 位員工。")
        st.subheader("02｜營業準備")
        if g["cash"] < STAFF_COST:
            st.warning("資金不足以支付一位員工，請使用側欄重新開始遊戲。")
            return
        with st.form(f"decisions_{g['day']}"):
            prep = []
            for i, (col, p) in enumerate(zip(st.columns(3), PRODUCTS)):
                with col:
                    prep.append(st.number_input(f"{p['name']} 備料（杯）", min_value=0,
                                                max_value=150, value=suggested[i], step=1))
            staff = st.slider("員工人數", 1, 5, min(5, suggested_staff))
            st.caption(f"每位員工每日成本 NT${STAFF_COST}，可製作 {STAFF_CAPACITY} 杯。")
            start = st.form_submit_button("開始今日營業", type="primary")
        if start:
            expense = sum(q * p["cost"] for q, p in zip(prep, PRODUCTS)) + staff * STAFF_COST
            if expense > g["cash"]:
                st.error(f"預計支出 NT${expense:,} 超過現有資金，請減少備料或員工。")
            else:
                result = simulate(g["seed"], g["day"], prep, staff, predicted)
                g["cash"] += result["profit"]
                g["result"] = result
                g["history"].append({"日期": g["day"], "淨利": result["profit"], "資金": g["cash"],
                                     "實際需求": sum(row["實際需求"] for row in result["rows"]),
                                     "售出": sum(row["售出"] for row in result["rows"]),
                                     "備料": sum(row["備料"] for row in result["rows"])})
                g["stage"] = "result"
                st.rerun()
    else:
        r = g["result"]
        st.subheader("03｜今日營業結算")
        a, b, c, d = st.columns(4)
        a.metric("營業額", f"${r['revenue']:,}")
        b.metric("備料成本", f"${r['material_cost']:,}")
        c.metric("人事成本", f"${r['labor_cost']:,}")
        d.metric("今日淨利", f"${r['profit']:,}")
        st.dataframe(r["rows"], hide_index=True, use_container_width=True)
        day_mae = sum(abs(row["AI 預測需求"] - row["實際需求"]) for row in r["rows"]) / len(r["rows"])
        st.metric("當日需求預測平均絕對誤差", f"{day_mae:.2f} 杯")
        st.caption("此指標比較當日 AI 預測與模擬實際需求，不等同於模型訓練時的測試集 MAE。")
        a, b = st.columns(2)
        a.metric("需求滿足率", f"{r['fulfillment']:.0%}")
        b.metric("備料剩餘率", f"{r['waste']:.0%}")
        if r["profit"] >= 0:
            st.success("今日營業有獲利！")
        else:
            st.warning("今日營業虧損，請留意備料與人事成本。")
        if r["waste"] > 0.2:
            st.write("經營提示：剩餘備料較多，可考慮降低備料量。")
        if r["fulfillment"] < 0.9:
            st.write("經營提示：部分需求未被滿足，可檢查備料及員工產能。")
        st.subheader("04｜歷日營業紀錄")
        st.dataframe(g["history"], hide_index=True, use_container_width=True)
        if g["day"] == CHALLENGE_DAYS or g["cash"] < STAFF_COST:
            if st.button("查看最終店長評級", type="primary"):
                g["stage"] = "finished"
                st.rerun()
        elif st.button("進入下一天", type="primary"):
            g["day"] += 1
            g["stage"] = "setup"
            st.rerun()


if __name__ == "__main__":
    main()
