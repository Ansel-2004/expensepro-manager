from flask import Flask, render_template, request, redirect, session
from flask import make_response
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import letter
import sqlite3


app = Flask(__name__)
app.secret_key = "expense_secret"

# ---------------- DATABASE ---------------- #

def create_tables():

    conn = sqlite3.connect('database.db')
    cur = conn.cursor()

    # USERS TABLE

    cur.execute('''
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            password TEXT
        )
    ''')

    # EXPENSE TABLE

    cur.execute('''
        CREATE TABLE IF NOT EXISTS expenses(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            amount INTEGER,
            category TEXT,
            date TEXT
        )
    ''')

    conn.commit()
    conn.close()

create_tables()

# ---------------- HOME ---------------- #

@app.route('/')
def home():
    return render_template('index.html')

# ---------------- REGISTER ---------------- #

@app.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':

        username = request.form['username']
        password = request.form['password']

        conn = sqlite3.connect('database.db')
        cur = conn.cursor()

        cur.execute(
            "INSERT INTO users(username,password) VALUES(?,?)",
            (username, password)
        )

        conn.commit()
        conn.close()

        return redirect('/login')

    return render_template('register.html')

# ---------------- LOGIN ---------------- #

@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        username = request.form['username']
        password = request.form['password']

        conn = sqlite3.connect('database.db')
        cur = conn.cursor()

        cur.execute(
            "SELECT * FROM users WHERE username=? AND password=?",
            (username, password)
        )

        user = cur.fetchone()

        conn.close()

        if user:

            session['user'] = username

            return redirect('/dashboard')

        else:
            return "Invalid Username or Password"

    return render_template('login.html')

# ---------------- DASHBOARD ---------------- #

@app.route('/dashboard')
def dashboard():

    if 'user' not in session:
        return redirect('/login')

    month = request.args.get('month')
    year = request.args.get('year')
    category = request.args.get('category')

    conn = sqlite3.connect('database.db')
    cur = conn.cursor()

    # FILTER QUERY

    query = "SELECT * FROM expenses WHERE 1=1"
    params = []

    if month:
        query += " AND strftime('%m', date)=?"
        params.append(month)

    if year:
        query += " AND strftime('%Y', date)=?"
        params.append(year)

    if category:
        query += " AND category=?"
        params.append(category)

    cur.execute(query, params)

    expenses = cur.fetchall()

    # TOTAL EXPENSE

    total_query = "SELECT SUM(amount) FROM expenses WHERE 1=1"
    total_params = []

    if month:
        total_query += " AND strftime('%m', date)=?"
        total_params.append(month)

    if year:
        total_query += " AND strftime('%Y', date)=?"
        total_params.append(year)

    if category:
        total_query += " AND category=?"
        total_params.append(category)

    cur.execute(total_query, total_params)

    total = cur.fetchone()[0]

    if total is None:
        total = 0

    # TOTAL CATEGORIES

    cur.execute("""

        SELECT COUNT(DISTINCT category)

        FROM expenses

    """)

    total_categories = cur.fetchone()[0]

    # HIGHEST CATEGORY

    highest_category = "No Data"
    highest_category_amount = 0

    highest_query = """

        SELECT category, SUM(amount) as total

        FROM expenses

        WHERE 1=1

    """

    highest_params = []

    if month:
        highest_query += " AND strftime('%m', date)=?"
        highest_params.append(month)

    if year:
        highest_query += " AND strftime('%Y', date)=?"
        highest_params.append(year)

    highest_query += """

        GROUP BY category

        ORDER BY total DESC

        LIMIT 1

    """

    cur.execute(highest_query, highest_params)

    highest_data = cur.fetchone()

    if highest_data:

        highest_category = highest_data[0]
        highest_category_amount = highest_data[1]

    conn.close()

    return render_template(
        'dashboard.html',
        expenses=expenses,
        total=total,
        total_categories=total_categories,
        highest_category=highest_category,
        highest_category_amount=highest_category_amount
    )
# ---------------- ADD EXPENSE ---------------- #

@app.route('/add', methods=['POST'])
def add_expense():

    title = request.form['title']
    amount = request.form['amount']
    category = request.form['category']
    date = request.form['date']

    conn = sqlite3.connect('database.db')
    cur = conn.cursor()

    cur.execute(
        "INSERT INTO expenses(title,amount,category,date) VALUES(?,?,?,?)",
        (title, amount, category, date)
    )

    conn.commit()
    conn.close()

    return redirect('/dashboard')

# ---------------- DELETE EXPENSE ---------------- #

@app.route('/delete/<int:id>')
def delete_expense(id):

    conn = sqlite3.connect('database.db')
    cur = conn.cursor()

    cur.execute("DELETE FROM expenses WHERE id=?", (id,))

    conn.commit()
    conn.close()

    return redirect('/dashboard')

# ---------------- RUN ---------------- #
#chart
@app.route('/chart')
def chart():

    if 'user' not in session:
        return redirect('/login')

    conn = sqlite3.connect('database.db')
    cur = conn.cursor()

    cur.execute("""
        SELECT category, SUM(amount)
        FROM expenses
        GROUP BY category
    """)

    data = cur.fetchall()

    conn.close()

    labels = []
    values = []

    for item in data:
        labels.append(item[0])
        values.append(item[1])

    return render_template(
        'chart.html',
        labels=labels,
        values=values
    )

# ---------------- EDIT PAGE ---------------- #

@app.route('/edit/<int:id>')
def edit(id):

    conn = sqlite3.connect('database.db')
    cur = conn.cursor()

    cur.execute(
        "SELECT * FROM expenses WHERE id=?",
        (id,)
    )

    expense = cur.fetchone()

    conn.close()

    return render_template(
        'edit.html',
        expense=expense
    )

# ---------------- REPORT PDF ---------------- #

@app.route('/report')
def report():

    if 'user' not in session:
        return redirect('/login')

    from flask import send_file
    from reportlab.platypus import SimpleDocTemplate
    from reportlab.platypus import Table
    from reportlab.platypus import TableStyle
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter

    conn = sqlite3.connect('database.db')
    cur = conn.cursor()

    cur.execute("SELECT * FROM expenses")

    expenses = cur.fetchall()

    conn.close()

    pdf_file = "expense_report.pdf"

    document = SimpleDocTemplate(
        pdf_file,
        pagesize=letter
    )

    data = [

        ["Title", "Amount", "Category", "Date"]

    ]

    total = 0

    for expense in expenses:

        data.append([

            expense[1],
            str(expense[2]),
            expense[3],
            expense[4]

        ])

        total += expense[2]

    data.append([
        "",
        "",
        "Total Expense",
        str(total)
    ])

    table = Table(data)

    style = TableStyle([

        ('BACKGROUND', (0,0), (-1,0), colors.blue),

        ('TEXTCOLOR', (0,0), (-1,0), colors.white),

        ('GRID', (0,0), (-1,-1), 1, colors.black),

        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold')

    ])

    table.setStyle(style)

    elements = [table]

    document.build(elements)

    return send_file(
        pdf_file,
        as_attachment=True
    )
# ---------------- LOGOUT ---------------- #

@app.route('/logout')
def logout():

    session.pop('user', None)

    return redirect('/login')

@app.route('/addexpense')
def addexpense():

    return render_template('addexpense.html')
if __name__ == '__main__':
    app.run(debug=True)