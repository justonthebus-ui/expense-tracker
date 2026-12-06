import os
from datetime import date, datetime

from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, url_for

import database

# 讀取同資料夾的 .env，把裡面的金鑰放進環境變數
load_dotenv()

app = Flask(__name__)
# flash 訊息需要 secret_key。
# 部署到網路上時，從伺服器的環境變數讀取真正的金鑰；在自己電腦上沒設定，就用開發用的字串
app.secret_key = os.environ.get("SECRET_KEY", "expense-tracker-local")

database.init_db()


# ---------- 表單檢查工具 ----------

# 圓餅圖和分類長條共用的顏色，依序分配給各分類
PALETTE = ["#4f7cff", "#ff8a4c", "#22b8a6", "#f5b83d",
           "#a76bf0", "#ef5da8", "#5ac8fa", "#94a3b8"]


def shift_month(month, delta):
    """把 2026-12 這種月份往前或往後移 delta 個月，例如 delta=-1 得到 2026-11"""
    year, mon = map(int, month.split("-"))
    total = year * 12 + (mon - 1) + delta
    return f"{total // 12:04d}-{total % 12 + 1:02d}"


def parse_month(text):
    """把 YYYY-MM 轉成標準格式，格式不對就回傳本月"""
    try:
        return datetime.strptime(text, "%Y-%m").strftime("%Y-%m")
    except (TypeError, ValueError):
        return date.today().strftime("%Y-%m")


KIND_LABELS = {"expense": "支出", "income": "收入"}


def read_expense_form(form):
    """從表單讀出日期、分類、品項、金額、種類；有錯回傳 (None, 錯誤訊息)"""
    kind = form.get("kind", "expense")
    if kind not in database.KINDS:
        return None, "種類只能是支出或收入"

    try:
        day = date.fromisoformat(form.get("date", "").strip()).isoformat()
    except ValueError:
        return None, "日期格式要像 2026-11-21"

    item = form.get("item", "").strip()
    if not item:
        return None, "品項不能空白"

    category = form.get("category", "").strip() or "其他"

    try:
        amount = int(form.get("amount", "").strip())
    except ValueError:
        return None, "金額要是整數"
    if amount <= 0:
        return None, "金額要大於 0"

    return (day, category, item, amount, kind), None


# ---------- 頁面 ----------

@app.route("/")
def index():
    month = parse_month(request.args.get("month"))
    rows = database.list_expenses(month)
    totals = database.get_category_totals(month)
    grand_total = sum(total for _, total in totals)
    income, expense = database.get_month_summary(month)

    # 每個分類配一個顏色；超過色票數量就從頭循環
    colors = [PALETTE[i % len(PALETTE)] for i in range(len(totals))]
    chart_data = {
        "labels": [category for category, _ in totals],
        "values": [total for _, total in totals],
        "colors": colors,
    }

    return render_template(
        "index.html",
        month=month,
        prev_month=shift_month(month, -1),
        next_month=shift_month(month, 1),
        rows=rows,
        totals=totals,
        colors=colors,
        chart_data=chart_data,
        grand_total=grand_total,
        income=income,
        expense=expense,
        balance=income - expense,
        today=date.today().isoformat(),
    )


@app.route("/add", methods=["POST"])
def add():
    data, error = read_expense_form(request.form)
    if error:
        flash(error, "error")
    else:
        database.add_expense(*data)
        day, category, item, amount, kind = data
        flash(f"已記錄{KIND_LABELS[kind]}：{day} [{category}] {item} {amount} 元", "success")
        # 新增完跳到那筆資料所在的月份
        return redirect(url_for("index", month=day[:7]))
    return redirect(url_for("index"))


@app.route("/edit/<int:expense_id>", methods=["GET", "POST"])
def edit(expense_id):
    row = database.get_expense(expense_id)
    if row is None:
        flash(f"找不到第 {expense_id} 筆", "error")
        return redirect(url_for("index"))

    if request.method == "POST":
        data, error = read_expense_form(request.form)
        if error:
            flash(error, "error")
            return render_template("edit.html", row=row, form=request.form)
        database.update_expense(expense_id, *data)
        flash(f"已更新第 {expense_id} 筆", "success")
        return redirect(url_for("index", month=data[0][:7]))

    return render_template("edit.html", row=row, form=None)


@app.route("/delete/<int:expense_id>", methods=["POST"])
def delete(expense_id):
    row = database.get_expense(expense_id)
    if row and database.delete_expense(expense_id):
        flash(f"已刪除「{row[1]} {row[3]} {row[4]} 元」", "success")
        return redirect(url_for("index", month=row[1][:7]))
    flash(f"找不到第 {expense_id} 筆", "error")
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)
