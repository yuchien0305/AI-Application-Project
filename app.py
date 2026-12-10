# Tea Tycoon AI - 手搖飲店經營模擬遊戲 v0.1
# 執行方式：python -m streamlit run app.py
import math
import random

PRODUCTS = [
    {"name": "珍珠奶茶", "icon": "🧋", "price": 60, "cost": 25, "base": 38},
    {"name": "紅茶拿鐵", "icon": "🥛", "price": 65, "cost": 28, "base": 26},
    {"name": "四季春茶", "icon": "🍵", "price": 45, "cost": 15, "base": 30},
]
STAFF_COST = 250  # 每位員工一天的模擬成本
STAFF_CAPACITY = 50  # 每位員工每天可製作的杯數
START_CASH = 10000


def get_day(seed, day):
    """產生每日環境；需求不受玩家決策影響。"""
    rng = random.Random(seed + day * 1009)
    weather = rng.choice(["晴天", "陰天", "雨天"])
    temp = rng.randint(20, 34)
    weekend = (day - 1) % 7 >= 5
    return {"weather": weather, "temp": temp, "weekend": weekend}


def forecast(env):
    """第一版使用規則式估算，尚未使用訓練完成的 AI 模型。"""
    factor = {"晴天": 1.15, "陰天": 1.0, "雨天": 0.75}[env["weather"]]
    factor *= 1 + (env["temp"] - 25) * 0.025
    if env["weekend"]:
        factor *= 1.2
    return [max(1, round(p["base"] * factor)) for p in PRODUCTS]


def simulate(seed, day, prep, staff):
    env = get_day(seed, day)
    predicted = forecast(env)
    rng = random.Random(seed + day * 2017 + 99)
    demand = [max(0, round(x * rng.uniform(0.78, 1.25))) for x in predicted]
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
        rows.append({"品項": p["name"], "預估需求": predicted[i], "實際需求": demand[i],
                     "備料": prep[i], "售出": sold[i], "剩餘": prep[i] - sold[i],
                     "未滿足需求": demand[i] - sold[i]})
    return {"revenue": revenue, "material_cost": material_cost, "labor_cost": labor_cost,
            "profit": revenue - material_cost - labor_cost, "rows": rows,
            "fulfillment": sum(sold) / max(1, sum(demand)),
            "waste": (sum(prep) - sum(sold)) / max(1, sum(prep))}


def new_game():
    return {"seed": random.randint(1, 1000000000), "day": 1,
            "cash": START_CASH, "stage": "setup", "history": [], "result": None}


def main():
    import streamlit as st
    st.set_page_config(page_title="Tea Tycoon AI", page_icon="🧋", layout="wide")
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
    <div class="tea-banner"><h1>🧋 Tea Tycoon AI</h1><p>手搖飲店經營模擬遊戲 · Prototype v0.1</p></div>
    """, unsafe_allow_html=True)

    if "tea_game" not in st.session_state:
        st.subheader("歡迎來到你的手搖飲店！")
        st.write("每天觀察天氣、決定備料與員工人數，完成營業並累積資金。")
        st.info("初始資金 NT$10,000。每天未售出的備料不保留至隔天。")
        if st.button("開始遊戲", type="primary"):
            st.session_state.tea_game = new_game()
            st.rerun()
        return

    g = st.session_state.tea_game
    env = get_day(g["seed"], g["day"])
    predicted = forecast(env)
    suggested = [math.ceil(x * 1.1) for x in predicted]
    suggested_staff = max(1, math.ceil(sum(predicted) / STAFF_CAPACITY))
    if st.sidebar.button("重新開始遊戲"):
        del st.session_state.tea_game
        st.rerun()
    st.sidebar.caption("第一版：模擬需求與規則式建議，尚未接入正式 AI 模型。")
    weather_icon = {"晴天": "☀️", "陰天": "☁️", "雨天": "🌧️"}[env["weather"]]
    a, b, c, d = st.columns(4)
    a.metric("營業日", f"Day {g['day']}")
    b.metric("目前資金", f"NT$ {g['cash']:,}")
    c.metric("天氣", weather_icon + " " + env["weather"])
    d.metric("氣溫", f"{env['temp']}°C")
    st.caption("假日" if env["weekend"] else "平日")

    if g["stage"] == "setup":
        st.subheader("01｜智慧經營建議")
        st.caption("目前為規則式需求估算，未來可替換成機器學習模型。")
        for col, p, pred, qty in zip(st.columns(3), PRODUCTS, predicted, suggested):
            with col:
                st.markdown(f"**{p['icon']} {p['name']}**")
                st.write(f"售價 ${p['price']} ｜每杯備料成本 ${p['cost']}")
                st.metric("預估需求", f"{pred} 杯")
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
                result = simulate(g["seed"], g["day"], prep, staff)
                g["cash"] += result["profit"]
                g["result"] = result
                g["history"].append({"日期": g["day"], "淨利": result["profit"], "資金": g["cash"]})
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
        if st.button("進入下一天", type="primary"):
            g["day"] += 1
            g["stage"] = "setup"
            st.rerun()


if __name__ == "__main__":
    main()
