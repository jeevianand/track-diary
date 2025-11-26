from flask import Flask, render_template, request, jsonify
import mysql.connector
import random
from datetime import datetime

app = Flask(__name__)

# ---------- DB CONNECTION ----------

def get_db():
    conn = mysql.connector.connect(
        host="localhost",
        user="root",          # change if needed
        password="Jeevi24@",          # change if needed
        database="trade_diary"
    )
    return conn

# ---------- POPUP MESSAGES ----------

positive_msgs = [
    "Great job Jei! Super da, keep going.",
    "You did well today pa. All the best for the next trade.",
    "Solid trade da! Your analysis worked perfectly.",
    "Profit is profit — good discipline bruu."
]

negative_msgs = [
    "It's okay Jei, don't feel bad pa. Loss is part of the market.",
    "Loss doesn’t define you. You’ll bounce back stronger.",
    "Take a deep breath. Tomorrow will be better.",
    "Good effort. Learn and move on — you got this."
]

neutral_msgs = [
    "Break-even is also a win. Good control."
]

# ---------- PAGES ----------
@app.route("/welcome")
def welcome_page():
    return render_template("welcome.html")

@app.route("/")
def home():
    return render_template("welcome.html")


@app.route("/add_trade_page")
def add_trade_page():
    return render_template("add_trade.html")

@app.route("/history")
def history_page():
    return render_template("history.html")

@app.route("/dashboard")
def dashboard_page():
    return render_template("dashboard.html")

# ---------- API: ADD TRADE ----------

@app.route("/api/add_trade", methods=["POST"])
def api_add_trade():
    data = request.json

    symbol = data.get("symbol", "").upper()
    buy_price = float(data.get("buy_price", 0))
    sell_price = float(data.get("sell_price", 0))
    quantity = int(data.get("quantity", 0))
    trade_datetime_str = data.get("trade_datetime")
    notes = data.get("notes", "")
    reason = data.get("reason", "")
    emotion = data.get("emotion", "")
    strategy = data.get("strategy", "")

    # parse datetime (YYYY-MM-DDTHH:MM from input type="datetime-local")
    if trade_datetime_str:
        trade_datetime = datetime.strptime(trade_datetime_str, "%Y-%m-%dT%H:%M")
    else:
        trade_datetime = datetime.now()

    profit = round((sell_price - buy_price) * quantity, 2)

    # choose popup msg
    if profit > 0:
        msg = random.choice(positive_msgs)
    elif profit < 0:
        msg = random.choice(negative_msgs)
    else:
        msg = random.choice(neutral_msgs)

    conn = get_db()
    cur = conn.cursor()
    sql = """
        INSERT INTO trades
        (symbol, buy_price, sell_price, quantity, trade_datetime, notes, reason, emotion, strategy, profit)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """
    cur.execute(sql, (
        symbol, buy_price, sell_price, quantity,
        trade_datetime, notes, reason, emotion, strategy, profit
    ))
    conn.commit()
    cur.close()
    conn.close()

    return jsonify({"message": msg, "profit": float(profit)})

# ---------- API: GET TRADES (WITH FILTERS) ----------

@app.route("/api/trades", methods=["GET"])
def api_trades():
    symbol = request.args.get("symbol", "").strip().upper()
    strategy = request.args.get("strategy", "").strip()
    emotion = request.args.get("emotion", "").strip()
    outcome = request.args.get("outcome", "").strip()  # "profit", "loss", "all"
    date_from = request.args.get("date_from", "")
    date_to = request.args.get("date_to", "")

    query = "SELECT id, symbol, buy_price, sell_price, quantity, trade_datetime, notes, reason, emotion, strategy, profit FROM trades WHERE 1=1"
    params = []

    if symbol:
        query += " AND symbol = %s"
        params.append(symbol)

    if strategy:
        query += " AND strategy = %s"
        params.append(strategy)

    if emotion:
        query += " AND emotion = %s"
        params.append(emotion)

    if outcome == "profit":
        query += " AND profit > 0"
    elif outcome == "loss":
        query += " AND profit < 0"

    if date_from:
        query += " AND trade_datetime >= %s"
        params.append(date_from + " 00:00:00")

    if date_to:
        query += " AND trade_datetime <= %s"
        params.append(date_to + " 23:59:59")

    query += " ORDER BY trade_datetime DESC"

    conn = get_db()
    cur = conn.cursor(dictionary=True)
    cur.execute(query, tuple(params))
    rows = cur.fetchall()
    cur.close()
    conn.close()

    return jsonify(rows)

# ---------- API: DASHBOARD STATS ----------

@app.route("/api/dashboard", methods=["GET"])
def api_dashboard():
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    # total profit and counts
    cur.execute("SELECT COUNT(*) as total_trades, COALESCE(SUM(profit),0) as total_profit FROM trades")
    base = cur.fetchone()
    total_trades = base["total_trades"]
    total_profit = float(base["total_profit"])

    cur.execute("SELECT COUNT(*) as wins FROM trades WHERE profit > 0")
    wins = cur.fetchone()["wins"]

    cur.execute("SELECT COUNT(*) as losses FROM trades WHERE profit < 0")
    losses = cur.fetchone()["losses"]

    # avg win
    cur.execute("SELECT COALESCE(AVG(profit),0) as avg_win FROM trades WHERE profit > 0")
    avg_win = float(cur.fetchone()["avg_win"])

    # avg loss
    cur.execute("SELECT COALESCE(AVG(profit),0) as avg_loss FROM trades WHERE profit < 0")
    avg_loss = float(cur.fetchone()["avg_loss"])

    win_rate = (wins / total_trades * 100) if total_trades > 0 else 0.0

    # profit by symbol
    cur.execute("""
        SELECT symbol, COALESCE(SUM(profit),0) as profit_sum
        FROM trades
        GROUP BY symbol
        ORDER BY profit_sum DESC
    """)
    profit_by_symbol = [
        {"symbol": r["symbol"], "profit": float(r["profit_sum"])} for r in cur.fetchall()
    ]

    # profit by strategy
    cur.execute("""
        SELECT strategy, COALESCE(SUM(profit),0) as profit_sum
        FROM trades
        GROUP BY strategy
        ORDER BY profit_sum DESC
    """)
    profit_by_strategy = [
        {"strategy": r["strategy"], "profit": float(r["profit_sum"])} for r in cur.fetchall()
    ]

    # profit by emotion
    cur.execute("""
        SELECT emotion, COALESCE(SUM(profit),0) as profit_sum
        FROM trades
        GROUP BY emotion
        ORDER BY profit_sum DESC
    """)
    profit_by_emotion = [
        {"emotion": r["emotion"], "profit": float(r["profit_sum"])} for r in cur.fetchall()
    ]

    cur.close()
    conn.close()

    data = {
        "total_trades": total_trades,
        "total_profit": total_profit,
        "wins": wins,
        "losses": losses,
        "win_rate": win_rate,
        "avg_win": avg_win,
        "avg_loss": avg_loss,
        "profit_by_symbol": profit_by_symbol,
        "profit_by_strategy": profit_by_strategy,
        "profit_by_emotion": profit_by_emotion
    }

    return jsonify(data)

if __name__ == "__main__":
    app.run(debug=True)
