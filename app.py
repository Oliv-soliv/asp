from flask import Flask, render_template, request, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from datetime import timedelta

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///aspirants.db'
db = SQLAlchemy(app)

# ===== МОДЕЛИ =====
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(100))
    role = db.Column(db.String(50))
    enrollment_year = db.Column(db.Integer, nullable=True)
    group = db.Column(db.String(50), nullable=True)

class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200))
    deadline = db.Column(db.DateTime)
    status = db.Column(db.String(50), default='pending')
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    event_id = db.Column(db.Integer, db.ForeignKey('event.id'))
    is_fixed = db.Column(db.Boolean, default=False)

class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200))
    start_date = db.Column(db.DateTime)
    end_date = db.Column(db.DateTime)
    status = db.Column(db.String(50), default='pending')
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    tasks = db.relationship('Task', backref='event', lazy=True)
    is_fixed = db.Column(db.Boolean, default=False)
    created_by = db.Column(db.String(50), default='center_admin')  # кто создал
    year = db.Column(db.Integer, nullable=True)   # год набора
    group = db.Column(db.String(50), nullable=True)  # группа

class SupervisorRelation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    supervisor_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'))

# ===== СОЗДАНИЕ ТЕСТОВЫХ ДАННЫХ =====
with app.app_context():
    db.create_all()
    
    # Пользователи
    users_data = [
        ('ivan', '123', 'student'),
        ('maria', '123', 'student'),
        ('prof', '123', 'teacher'),
        ('alexey', '123', 'student'),
        ('head', '123', 'department_head'),
        ('center', '123', 'center_admin'),
    ]
    
    for username, password, role in users_data:
        if not User.query.filter_by(username=username).first():
            user = User(username=username, password=password, role=role)
            db.session.add(user)
    
    db.session.commit()
    
    # Связи
    prof = User.query.filter_by(username='prof').first()
    students = User.query.filter_by(role='student').all()
    
    for student in students:
        if not SupervisorRelation.query.filter_by(supervisor_id=prof.id, student_id=student.id).first():
            db.session.add(SupervisorRelation(supervisor_id=prof.id, student_id=student.id))
    
    db.session.commit()
    
    # Мероприятия для Ивана
    ivan = User.query.filter_by(username='ivan').first()
    if ivan and not Event.query.filter_by(user_id=ivan.id).first():
        event1 = Event(
            title="Кандидатский экзамен",
            start_date=datetime(2025, 1, 15),
            end_date=datetime(2025, 2, 28),
            status="pending",
            user_id=ivan.id
        )
        event2 = Event(
            title="Публикация статьи ВАК",
            start_date=datetime(2025, 3, 1),
            end_date=datetime(2025, 6, 1),
            status="progress",
            user_id=ivan.id
        )
        db.session.add_all([event1, event2])
        db.session.commit()

# ===== МАРШРУТЫ (БЕЗ АВТОРИЗАЦИИ) =====
@app.route('/')
def welcome():
    return render_template('welcome.html')

@app.route('/chart')
def chart():
    return render_template('chart.html')

@app.route('/supervisor')
def supervisor():
    return render_template('supervisor.html')

@app.route('/department')
def department():
    return render_template('department.html')

@app.route('/admin')
def admin():
    return render_template('admin.html')

@app.route('/templates')
def templates():
    return render_template('templates.html')

@app.route('/profile')
def profile():
    return render_template('profile.html')

@app.route('/supervisor_logs')
def supervisor_logs():
    return render_template('supervisor_logs.html')

@app.route('/student_chart/<int:student_id>')
def student_chart(student_id):
    student = User.query.get(student_id)
    if not student:
        return f"Студент с id={student_id} не найден"
    
    tasks = Task.query.filter_by(user_id=student_id).all()
    events = Event.query.filter_by(user_id=student_id).all()
    
    return render_template('student_chart.html', 
                          student=student, 
                          tasks=tasks, 
                          events=events)

@app.route('/api/all_students')
def api_all_students():
    students = User.query.filter_by(role='student').all()
    return {'students': [{'id': s.id, 'name': s.username} for s in students]}

@app.route('/api/create_standalone_task', methods=['POST'])
def api_create_standalone_task():
    data = request.get_json()
    title = data.get('title')
    deadline = datetime.strptime(data.get('deadline'), '%Y-%m-%d')
    user_id = data.get('user_id')
    is_fixed = data.get('is_fixed', False)
    
    task = Task(
        title=title,
        deadline=deadline,
        status='pending',
        user_id=user_id,
        event_id=None,
        is_fixed=is_fixed
    )
    db.session.add(task)
    db.session.commit()
    
    return {'status': 'ok', 'task_id': task.id}

@app.route('/api/all_supervisors_and_students')
def api_all_supervisors_and_students():
    supervisors = User.query.filter_by(role='teacher').all()
    students = User.query.filter_by(role='student').all()
    return {
        'supervisors': [{'id': s.id, 'name': s.username} for s in supervisors],
        'students': [{'id': s.id, 'name': s.username} for s in students]
    }

@app.route('/api/events_for_department')
def api_events_for_department():
    supervisor_id = request.args.get('supervisor_id')
    student_id = request.args.get('student_id')
    year = request.args.get('year')
    group = request.args.get('group')
    
    query = Event.query
    
    # Фильтр по студенту
    if student_id and student_id != 'all':
        query = query.filter_by(user_id=int(student_id))
    # Фильтр по научному руководителю
    elif supervisor_id and supervisor_id != 'all':
        relations = SupervisorRelation.query.filter_by(supervisor_id=int(supervisor_id)).all()
        student_ids = [r.student_id for r in relations]
        if student_ids:
            query = query.filter(Event.user_id.in_(student_ids))
        else:
            query = query.filter(False)
    
    events = query.all()
    
    # Фильтрация по году набора и группе (на уровне Python, так как в БД пока нет этих полей)
    result = []
    for event in events:
        student = User.query.get(event.user_id)
        if not student:
            continue
        
        # Здесь нужно будет добавить поля enrollment_year и group в модель User
        # Пока используем заглушки
        student_year = getattr(student, 'enrollment_year', None)
        student_group = getattr(student, 'group', None)
        
        if year and year != 'all' and str(student_year) != year:
            continue
        if group and group != 'all' and student_group != group:
            continue
        
        result.append({
            'id': event.id,
            'title': event.title,
            'start_date': event.start_date.strftime('%d.%m.%Y'),
            'end_date': event.end_date.strftime('%d.%m.%Y'),
            'is_fixed': getattr(event, 'is_fixed', False),
            'student_name': student.username,
            'enrollment_year': student_year,
            'group': student_group,
            'tasks': [{
                'id': t.id,
                'title': t.title,
                'deadline': t.deadline.strftime('%d.%m.%Y') if t.deadline else None,
                'status': t.status
            } for t in event.tasks]
        })
    
    return {'events': result}

@app.route('/api/add_task_to_event', methods=['POST'])
def api_add_task_to_event():
    data = request.get_json()
    event_id = data.get('event_id')
    title = data.get('title')
    deadline_str = data.get('deadline')
    
    if not event_id or not title or not deadline_str:
        return {'error': 'Заполните все поля'}, 400
    
    deadline = datetime.strptime(deadline_str, '%Y-%m-%d')
    
    event = Event.query.get(event_id)
    if not event:
        return {'error': 'Мероприятие не найдено'}, 404
    
    # Проверяем жёсткую фиксацию
    if hasattr(event, 'is_fixed') and event.is_fixed:
        return {'error': 'Это мероприятие с жёсткой фиксацией, изменять нельзя'}, 403
    
    task = Task(
        title=title,
        deadline=deadline,
        status='pending',
        user_id=event.user_id,  # задача назначается тому же студенту, что и мероприятие
        event_id=event_id
    )
    db.session.add(task)
    db.session.commit()
    
    return {'status': 'ok', 'task_id': task.id}

@app.route('/api/get_standalone_tasks/<int:student_id>')
def api_get_standalone_tasks(student_id):
    tasks = Task.query.filter_by(user_id=student_id, event_id=None).all()
    return {'tasks': [{
        'id': t.id,
        'title': t.title,
        'deadline': t.deadline.strftime('%d.%m.%Y') if t.deadline else None,
        'status': t.status,
        'is_fixed': t.is_fixed  # ← ДОБАВИТЬ
    } for t in tasks]}

@app.route('/api/create_student_with_default_tasks', methods=['POST'])
def create_student_with_default_tasks():
    from datetime import datetime, timedelta
    import time
    
    # Генерируем уникальное имя
    username = f"new_student_{int(time.time())}"
    
    # 1. Создаём аспиранта (без научного руководителя)
    student = User(username=username, password='123', role='student')
    db.session.add(student)
    db.session.commit()
    
    # 2. Вшитая задача 1: выбор научного руководителя и темы (через 1 месяц)
    task1 = Task(
        title="Выбрать научного руководителя и утвердить тему диссертации",
        deadline=datetime.now() + timedelta(days=30),
        status='pending',
        user_id=student.id,
        is_fixed=False,
        event_id=None
    )
    
    # 3. Вшитая задача 2: итоговая аттестация (через 2 года = 730 дней)
    task2 = Task(
        title="Пройти итоговую аттестацию (предзащита)",
        deadline=datetime.now() + timedelta(days=730),
        status='pending',
        user_id=student.id,
        is_fixed=False,
        event_id=None
    )
    
    db.session.add_all([task1, task2])
    db.session.commit()
    
    return {
        'status': 'ok',
        'username': username,
        'password': '123',
        'message': f'Создан аспирант {username} с вшитыми задачами (научрук не назначен)'
    }

@app.route('/api/my_standalone_tasks')
def api_my_standalone_tasks():
    tasks = Task.query.filter_by(event_id=None).all()
    return {'tasks': [{
        'id': t.id,
        'title': t.title,
        'deadline': t.deadline.strftime('%d.%m.%Y') if t.deadline else None,
        'status': t.status,
        'is_fixed': t.is_fixed
    } for t in tasks]}

@app.route('/api/complete_standalone_task/<int:task_id>', methods=['POST'])
def api_complete_standalone_task(task_id):
    task = Task.query.get(task_id)
    if not task:
        return {'error': 'Задача не найдена'}, 404
    task.status = 'completed'
    db.session.commit()
    return {'status': 'ok'}

@app.route('/api/calendar_events')
def api_calendar_events():
    from flask_login import current_user
    # Пока без авторизации — для всех
    events = []
    
    # Задачи
    tasks = Task.query.all()
    for task in tasks:
        student = User.query.get(task.user_id)
        events.append({
            'date': task.deadline.strftime('%Y-%m-%d'),
            'title': task.title,
            'type': 'task',
            'status': task.status,
            'status_text': 'Выполнено' if task.status == 'completed' else ('Просрочено' if task.status == 'overdue' else ('В процессе' if task.status == 'progress' else 'Предстоит'))
        })
    
    # Мероприятия (интервалы)
    interval_events = Event.query.all()
    for event in interval_events:
        start = event.start_date
        end = event.end_date
        current = start
        while current <= end:
            events.append({
                'date': current.strftime('%Y-%m-%d'),
                'title': event.title,
                'type': 'event',
                'status': event.status,
                'status_text': 'Выполнено' if event.status == 'completed' else ('Просрочено' if event.status == 'overdue' else ('В процессе' if event.status == 'progress' else 'Предстоит'))
            })
            current += timedelta(days=1)
    
    return {'events': events}

@app.route('/api/create_event', methods=['POST'])
def api_create_event():
    data = request.get_json()
    title = data.get('title')
    start_date = datetime.strptime(data.get('start_date'), '%Y-%m-%d')
    end_date = datetime.strptime(data.get('end_date'), '%Y-%m-%d')
    is_fixed = data.get('is_fixed', False)
    year = data.get('year')
    group = data.get('group')
    
    event = Event(
        title=title,
        start_date=start_date,
        end_date=end_date,
        status='pending',
        user_id=None,  # пока не привязано к конкретному студенту
        is_fixed=is_fixed,
        created_by='center_admin',
        year=year if year and year != 'all' else None,
        group=group if group and group != 'all' else None
    )
    db.session.add(event)
    db.session.commit()
    
    return {'status': 'ok', 'event_id': event.id}

@app.route('/test')
def test():
    return "Сервер работает!"

if __name__ == '__main__':
    app.run(debug=True)