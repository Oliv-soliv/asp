from flask import Flask, render_template

app = Flask(__name__)

# Главная страница (welcome) - выбор роли
@app.route('/')
def welcome():
    return render_template('welcome.html')

# Страница аспиранта (график и задачи)
@app.route('/chart')
def chart():
    return render_template('chart.html')

# Страница научного руководителя
@app.route('/supervisor')
def supervisor():
    return render_template('supervisor.html')

@app.route('/test')
def test():
    return "Сервер работает!"

if __name__ == '__main__':
    app.run(debug=True)