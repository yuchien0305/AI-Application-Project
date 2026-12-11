"""茶謀：以模擬資料訓練 Random Forest 需求預測模型。
執行 python ai_model.py，產生資料、模型與測試結果。
"""
import csv
import random
from pathlib import Path

import joblib
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parent
PRODUCT_NAMES = ['珍珠奶茶', '紅茶拿鐵', '四季春茶']
WEATHERS = ['晴天', '陰天', '雨天']
BASE_DEMAND = [38, 26, 30]
MODEL_PATH = ROOT / 'demand_model.joblib'


def encode(env):
    """把環境轉成數值特徵：氣溫、假日、三個天氣指標。"""
    return [env['temp'], int(env['weekend'])] + [
        int(env['weather'] == w) for w in WEATHERS
    ]


def generate_data(n=1000, seed=42):
    """沿用 v0.1 模擬需求的假設，產生獨立的歷史營業日。"""
    rng = random.Random(seed)
    records, X, y = [], [], []
    for _ in range(n):
        env = {'temp': rng.randint(20, 34),
               'weather': rng.choice(WEATHERS),
               'weekend': rng.random() < 2 / 7}
        factor = {'晴天': 1.15, '陰天': 1.0, '雨天': 0.75}[env['weather']]
        factor *= 1 + (env['temp'] - 25) * 0.025
        if env['weekend']:
            factor *= 1.2
        # 這是模擬顧客需求，而不是店家真實交易紀錄。
        demand = [max(0, round(max(1, round(b * factor)) * rng.uniform(0.78, 1.25)))
                  for b in BASE_DEMAND]
        records.append([env['temp'], env['weather'], int(env['weekend']), *demand])
        X.append(encode(env))
        y.append(demand)
    return records, X, y


def train():
    records, X, y = generate_data()
    data_path = ROOT / 'sales_history.csv'
    with data_path.open('w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow(['氣溫', '天氣', '是否假日', *PRODUCT_NAMES])
        writer.writerows(records)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42)
    model = RandomForestRegressor(n_estimators=60, max_depth=7,
                                  min_samples_leaf=5, random_state=42, n_jobs=1)
    model.fit(X_train, y_train)
    predicted = model.predict(X_test)
    mae = mean_absolute_error(y_test, predicted)
    per_product = mean_absolute_error(y_test, predicted, multioutput='raw_values')
    joblib.dump(model, MODEL_PATH)
    lines = ['茶謀 Random Forest 模型測試結果',
             '資料來源：1000 筆模擬營業日，非真實銷售資料',
             f'訓練資料：{len(X_train)} 筆；測試資料：{len(X_test)} 筆',
             f'整體 MAE：{mae:.2f} 杯（每品項平均）']
    lines += [f'{name} MAE：{value:.2f} 杯' for name, value in zip(PRODUCT_NAMES, per_product)]
    lines.append('限制：結果僅代表模擬環境中的預測表現。')
    result = '\n'.join(lines)
    (ROOT / 'model_results.txt').write_text(result + '\n', encoding='utf-8')
    print(result)
    print('已建立 sales_history.csv、demand_model.joblib、model_results.txt')
    return model


def predict_demand(env, model):
    """回傳三種飲品的需求預測，順序與遊戲商品一致。"""
    return [max(0, round(float(v))) for v in model.predict([encode(env)])[0]]


if __name__ == '__main__':
    model = train()
    for env in [{'temp': 32, 'weather': '晴天', 'weekend': True},
                {'temp': 20, 'weather': '雨天', 'weekend': False}]:
        print(f"{env['weather']} {env['temp']}°C {'假日' if env['weekend'] else '平日'}：")
        for name, qty in zip(PRODUCT_NAMES, predict_demand(env, model)):
            print(f'  {name}：{qty} 杯')
