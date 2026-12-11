"""茶謀 v0.4：配對經營策略實驗。與 app.py、ai_model.py 放在同一資料夾。"""
import csv
import math
from pathlib import Path
from statistics import mean

import joblib
from app import (PRODUCTS, STAFF_CAPACITY, STAFF_COST, START_CASH,
                 CHALLENGE_DAYS, get_day, baseline_demand, simulate)
from ai_model import MODEL_PATH, predict_demand

ROOT = Path(__file__).resolve().parent
STRATEGIES = ('固定策略', '規則式預測', 'Random Forest AI')
N_WEEKS = 100


def forecast(strategy, env, model):
    if strategy == STRATEGIES[0]:
        return [p['base'] for p in PRODUCTS]
    if strategy == STRATEGIES[1]:
        return baseline_demand(env)
    return predict_demand(env, model)


def run_week(seed, strategy, model):
    cash = START_CASH
    total_demand = total_sold = total_prep = 0
    completed = 0
    demand_trace = []
    for day in range(1, CHALLENGE_DAYS + 1):
        env = get_day(seed, day)
        pred = forecast(strategy, env, model)
        # 每組採用同一安全備料與人力規則，只有需求預測方式不同。
        prep = [min(150, math.ceil(q * 1.1)) for q in pred]
        staff = min(5, max(1, math.ceil(sum(pred) / STAFF_CAPACITY)))
        expense = sum(q * p['cost'] for q, p in zip(prep, PRODUCTS)) + staff * STAFF_COST
        if expense > cash:
            # 若無法支付策略所需支出，停止營業；剩餘天仍計入市場需求。
            break
        r = simulate(seed, day, prep, staff, pred)
        cash += r['profit']
        completed += 1
        actual = [row['實際需求'] for row in r['rows']]
        demand_trace.append(tuple(actual))
        total_demand += sum(actual)
        total_sold += sum(row['售出'] for row in r['rows'])
        total_prep += sum(prep)
    for day in range(completed + 1, CHALLENGE_DAYS + 1):
        r = simulate(seed, day, [0] * len(PRODUCTS), 0, [0] * len(PRODUCTS))
        actual = [row['實際需求'] for row in r['rows']]
        demand_trace.append(tuple(actual))
        total_demand += sum(actual)
    assert total_sold <= min(total_demand, total_prep)
    return {'情境編號': seed, '策略': strategy, '完成天數': completed,
            '七日淨利': cash - START_CASH, '需求杯數': total_demand,
            '售出杯數': total_sold, '備料杯數': total_prep,
            '需求滿足率(%)': 100 * total_sold / max(1, total_demand),
            '剩餘備料率(%)': 100 * (total_prep - total_sold) / max(1, total_prep)}, demand_trace


def summarize(rows):
    out = []
    for strategy in STRATEGIES:
        group = [r for r in rows if r['策略'] == strategy]
        demand = sum(r['需求杯數'] for r in group)
        sold = sum(r['售出杯數'] for r in group)
        prep = sum(r['備料杯數'] for r in group)
        out.append({'策略': strategy, '實驗組數': len(group),
                    '平均七日淨利': round(mean(r['七日淨利'] for r in group), 2),
                    '需求滿足率(%)': round(100 * sold / max(1, demand), 2),
                    '剩餘備料率(%)': round(100 * (prep - sold) / max(1, prep), 2),
                    '完成七日組數': sum(r['完成天數'] == CHALLENGE_DAYS for r in group)})
    return out


def write_csv(name, rows):
    with (ROOT / name).open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    if not MODEL_PATH.exists():
        raise SystemExit('找不到模型，請先執行 python ai_model.py。')
    model = joblib.load(MODEL_PATH)
    rows = []
    # 固定種子以利重現；每個情境的三種策略共享實際需求。
    for seed in range(10001, 10001 + N_WEEKS):
        expected_trace = None
        for strategy in STRATEGIES:
            row, trace = run_week(seed, strategy, model)
            if expected_trace is None:
                expected_trace = trace
            else:
                assert trace == expected_trace, '配對實驗需求不一致'
            rows.append(row)
    summary = summarize(rows)
    write_csv('strategy_comparison.csv', rows)
    write_csv('strategy_summary.csv', summary)
    lines = ['茶謀：經營策略比較實驗', f'{N_WEEKS} 組配對七日情境，共 {len(rows)} 次挑戰。',
             '每組實際需求相同；使用相同 10% 安全備料、人力與成本規則。',
             '固定策略為晴雨與溫度調整前的商品基準需求，不代表所有人工經營者。']
    for r in summary:
        lines.append(f"{r['策略']}：平均七日淨利 NT${r['平均七日淨利']:,.2f}；需求滿足率 {r['需求滿足率(%)']:.2f}%；剩餘備料率 {r['剩餘備料率(%)']:.2f}%；完成 {r['完成七日組數']}/{N_WEEKS} 組")
    ai = summary[2]
    for other in summary[:2]:
        lines.append(f"AI 相較{other['策略']}：淨利差 NT${ai['平均七日淨利']-other['平均七日淨利']:+,.2f}；需求滿足率差 {ai['需求滿足率(%)']-other['需求滿足率(%)']:+.2f} 個百分點；剩餘備料率差 {ai['剩餘備料率(%)']-other['剩餘備料率(%)']:+.2f} 個百分點。")
    lines += ['說明：需求滿足率=總售出/總需求；剩餘備料率=總剩餘/總備料。',
              '限制：模擬訓練與遊戲使用相近的需求假設；非真實交易資料，也不代表 AI 必然勝過規則式預測。',
              '已輸出 strategy_comparison.csv、strategy_summary.csv、strategy_results.txt。']
    report = '\n'.join(lines)
    (ROOT / 'strategy_results.txt').write_text(report + '\n', encoding='utf-8')
    print(report)


if __name__ == '__main__':
    main()
